//! Private bindings for the verified VT ABI.
use std::ffi::c_void;
use std::ptr::{self, NonNull};

mod history;
pub use history::{Format, History};

include!(concat!(env!("OUT_DIR"), "/constants.rs"));

type Handle = *mut c_void;
unsafe extern "C" {
    fn ghostty_terminal_new(
        allocator: *const c_void,
        out: *mut Handle,
        cols: u16,
        rows: u16,
    ) -> i32;
    fn ghostty_terminal_free(term: Handle);
    fn ghostty_terminal_get(term: Handle, field: i32, out: *mut c_void) -> i32;
    fn ghostty_terminal_set(term: Handle, option: i32, value: *const c_void) -> i32;
    fn ghostty_terminal_vt_write(term: Handle, bytes: *const u8, len: usize);
    fn ghostty_terminal_resize(term: Handle, cols: u16, rows: u16, width: u32, height: u32) -> i32;
    fn ghostty_terminal_compress(term: Handle, mode: i32, result: *mut i32) -> i32;
}

#[derive(Debug, PartialEq)]
pub enum Error {
    Geometry,
    Library(i32),
    MissingHandle,
    Processing,
    ReplyLimit,
    ExportLimit,
    Writer(std::io::ErrorKind),
    WriterPanic,
    CompressionIncomplete,
}

fn check(rc: i32) -> Result<(), Error> {
    if rc == SUCCESS {
        Ok(())
    } else {
        Err(Error::Library(rc))
    }
}

// Limit scratch workloads to one million cells regardless of the C type range.
fn geometry(cols: u16, rows: u16) -> Result<(), Error> {
    match u32::from(cols) * u32::from(rows) {
        1..=1_000_000 => Ok(()),
        _ => Err(Error::Geometry),
    }
}

struct Capture {
    bytes: [u8; 4096],
    len: usize,
    failed: bool,
}

// SAFETY: The pinned library calls synchronously with our live context. It
// lends data only for this call. Never allocate, panic, reenter or retain data.
unsafe extern "C" fn capture(_: Handle, user: Handle, data: *const u8, len: usize) {
    if len == 0 || user.is_null() {
        return;
    }
    let dst = unsafe { &mut *user.cast::<Capture>() };
    if data.is_null() || len > dst.bytes.len() - dst.len {
        dst.failed = true;
        return;
    }
    unsafe { ptr::copy_nonoverlapping(data, dst.bytes.as_mut_ptr().add(dst.len), len) };
    dst.len += len;
}

// NonNull keeps the sole owner !Send and !Sync. A move never relocates
// the callback target. No public raw pointers or borrowed C state.
pub struct Terminal {
    handle: NonNull<c_void>,
    context: NonNull<Capture>,
}

impl Terminal {
    pub fn new(cols: u16, rows: u16) -> Result<Self, Error> {
        geometry(cols, rows)?;
        let mut raw = ptr::null_mut();
        // SAFETY: default allocator, checked dimensions and writable handle slot.
        check(unsafe { ghostty_terminal_new(ptr::null(), &mut raw, cols, rows) })?;
        let handle = NonNull::new(raw).ok_or(Error::MissingHandle)?;
        let context = NonNull::from(Box::leak(Box::new(Capture {
            bytes: [0; 4096],
            len: 0,
            failed: false,
        })));
        let term = Self { handle, context };
        // SAFETY: terminal.h takes the pointers themselves. On this target a
        // C callback fits in const void*. Drop runs even on partial setup.
        unsafe {
            check(ghostty_terminal_set(raw, USERDATA, context.as_ptr().cast()))?;
            check(ghostty_terminal_set(
                raw,
                WRITE_PTY,
                capture as *const () as *const c_void,
            ))?;
        }
        Ok(term)
    }

    pub fn feed(&mut self, input: &[u8]) -> Result<(), Error> {
        // SAFETY: the slice remains readable during this synchronous call.
        unsafe { ghostty_terminal_vt_write(self.handle.as_ptr(), input.as_ptr(), input.len()) };
        self.status()
    }

    pub fn resize(&mut self, cols: u16, rows: u16) -> Result<(), Error> {
        geometry(cols, rows)?;
        // SAFETY: exclusive live handle, dimensions validated above.
        check(unsafe { ghostty_terminal_resize(self.handle.as_ptr(), cols, rows, 9, 18) })?;
        self.status()
    }

    fn status(&self) -> Result<(), Error> {
        let mut flag: u8 = 0;
        // SAFETY: this key returns a one-byte C bool. Callback activity has ended.
        unsafe {
            check(ghostty_terminal_get(
                self.handle.as_ptr(),
                PROCESSING_ERROR,
                ptr::addr_of_mut!(flag).cast(),
            ))?;
            if self.context.as_ref().failed {
                return Err(Error::ReplyLimit);
            }
        }
        if flag == 0 {
            Ok(())
        } else {
            Err(Error::Processing)
        }
    }

    fn cell(&self, field: i32) -> Result<u16, Error> {
        assert!(matches!(field, COLS | ROWS | CURSOR_X | CURSOR_Y));
        let mut value = 0u16;
        // SAFETY: only the four uint16_t keys below reach this private method.
        check(unsafe {
            ghostty_terminal_get(self.handle.as_ptr(), field, ptr::addr_of_mut!(value).cast())
        })?;
        Ok(value)
    }

    pub fn cursor(&self) -> Result<[u16; 2], Error> {
        Ok([self.cell(CURSOR_X)?, self.cell(CURSOR_Y)?])
    }

    pub fn size(&self) -> Result<[u16; 2], Error> {
        Ok([self.cell(COLS)?, self.cell(ROWS)?])
    }

    pub fn set_scrollback_budget(&mut self, bytes: usize) -> Result<(), Error> {
        // SAFETY: this option reads a size_t synchronously.
        check(unsafe {
            ghostty_terminal_set(
                self.handle.as_ptr(),
                SCROLLBACK_MAX_BYTES,
                ptr::addr_of!(bytes).cast(),
            )
        })
    }

    pub fn compress_history(&mut self) -> Result<(), Error> {
        let mut result = 0;
        // SAFETY: the live handle is exclusively borrowed and the result is writable.
        check(unsafe {
            ghostty_terminal_compress(self.handle.as_ptr(), COMPRESSION_FULL, &mut result)
        })?;
        if result != COMPRESSION_COMPLETE {
            return Err(Error::CompressionIncomplete);
        }
        Ok(())
    }

    pub fn replies(&self) -> &[u8] {
        // SAFETY: mutation requires &mut self. Nothing writes asynchronously.
        let capture = unsafe { self.context.as_ref() };
        &capture.bytes[..capture.len]
    }
}

impl Drop for Terminal {
    fn drop(&mut self) {
        let raw = self.handle.as_ptr();
        // SAFETY: sole owner. Even if clearing fails the context stays alive
        // through free. Cleanup cannot propagate errors or unwind.
        unsafe {
            let _ = ghostty_terminal_set(raw, WRITE_PTY, ptr::null());
            let _ = ghostty_terminal_set(raw, USERDATA, ptr::null());
            ghostty_terminal_free(raw);
            drop(Box::from_raw(self.context.as_ptr()));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reject_invalid_sizes_without_mutation() {
        for (w, h) in [(0, 1), (1, 0), (u16::MAX, u16::MAX)] {
            assert!(matches!(Terminal::new(w, h), Err(Error::Geometry)));
        }
        let mut t = Terminal::new(8, 4).unwrap();
        assert_eq!(t.resize(0, 4), Err(Error::Geometry));
        assert_eq!(t.size(), Ok([8, 4]));
        assert_eq!(check(-1), Err(Error::Library(-1)));
        assert_eq!(check(-123), Err(Error::Library(-123)));
    }

    #[test]
    fn capture_is_bounded_and_sticky() {
        let mut t = Terminal::new(10, 10).unwrap();
        assert_eq!(t.feed(&b"\x1b[6n".repeat(700)), Err(Error::ReplyLimit));
        assert!(t.replies().len() <= 4096);
        assert_eq!(t.feed(b""), Err(Error::ReplyLimit));
    }

    #[test]
    fn independent_handles_survive_moves_and_repeated_drop() {
        let mut survivor = Terminal::new(80, 24).unwrap();
        survivor.feed(b"ok").unwrap();
        for _ in 0..32 {
            let mut other = Terminal::new(40, 12).unwrap();
            other.feed(b"\x1b[6n").unwrap();
            std::mem::swap(&mut other, &mut survivor);
            survivor.feed(b"X\x1b[6n").unwrap();
            assert_eq!(survivor.replies(), b"\x1b[1;1R\x1b[1;2R");
            std::mem::swap(&mut other, &mut survivor);
        }
        assert!(survivor.replies().is_empty());
        assert_eq!(survivor.cursor(), Ok([2, 0]));
    }

    #[test]
    fn malformed_data_and_nul_do_not_truncate_input() {
        let mut t = Terminal::new(80, 24).unwrap();
        t.feed(b"\xff\0\x1b[2;3H").unwrap();
        assert_eq!(t.cursor(), Ok([2, 1]));
    }
}
