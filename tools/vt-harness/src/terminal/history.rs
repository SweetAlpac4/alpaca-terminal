use super::{check, Error, Handle, Terminal, FORMAT_HTML, FORMAT_PLAIN, FORMAT_VT, IO_ERROR};
use std::any::Any;
use std::ffi::c_void;
use std::io::Write;
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::ptr::{self, NonNull};
use std::slice;

const MAX_OUTPUT: usize = 32 * 1024 * 1024;

#[repr(C)]
struct Writer {
    write: unsafe extern "C" fn(*mut c_void, *const u8, usize) -> bool,
    userdata: *mut c_void,
}

unsafe extern "C" {
    #[cfg(test)]
    fn alpaca_history_page_end(term: Handle, first: u32, end: *mut u32) -> i32;
    fn alpaca_history_new(
        term: Handle,
        emit: i32,
        unwrap: bool,
        first_row: u32,
        row_limit: u32,
        out: *mut Handle,
    ) -> i32;
    fn ghostty_formatter_format(formatter: Handle, writer: Writer) -> i32;
    fn ghostty_formatter_format_alloc(
        formatter: Handle,
        allocator: *const c_void,
        output: *mut *mut u8,
        len: *mut usize,
    ) -> i32;
    fn ghostty_formatter_free(formatter: Handle);
    fn ghostty_free(allocator: *const c_void, output: *mut u8, len: usize);
}

#[derive(Clone, Copy)]
pub enum Format {
    Plain,
    Vt,
    Html,
}

impl Format {
    fn raw(self) -> i32 {
        match self {
            Self::Plain => FORMAT_PLAIN,
            Self::Vt => FORMAT_VT,
            Self::Html => FORMAT_HTML,
        }
    }
}

// A formatter holds untracked page references. The exclusive borrow forbids
// resize, feed and terminal drop until the formatter is dropped.
pub struct History<'a> {
    handle: NonNull<c_void>,
    _terminal: &'a mut Terminal,
}

struct Sink<'a, W> {
    output: &'a mut W,
    written: usize,
    limit: usize,
    error: Option<Error>,
    panic: Option<Box<dyn Any + Send>>,
}

unsafe extern "C" fn write<W: Write>(opaque: *mut c_void, data: *const u8, len: usize) -> bool {
    // SAFETY: format invokes this callback synchronously with its borrowed
    // buffer and the live stack context of the same concrete writer type.
    let sink = unsafe { &mut *opaque.cast::<Sink<'_, W>>() };
    if sink.error.is_some() {
        return false;
    }
    if data.is_null() || len > sink.limit - sink.written {
        sink.error = Some(Error::ExportLimit);
        return false;
    }
    let bytes = unsafe { slice::from_raw_parts(data, len) };
    match catch_unwind(AssertUnwindSafe(|| sink.output.write_all(bytes))) {
        Ok(Ok(())) => {
            sink.written += len;
            true
        }
        Ok(Err(error)) => {
            sink.error = Some(Error::Writer(error.kind()));
            false
        }
        Err(panic) => {
            // Drop the payload after C has finished. A payload may have a destructor.
            sink.panic = Some(panic);
            sink.error = Some(Error::WriterPanic);
            false
        }
    }
}

impl<'a> History<'a> {
    pub fn new(
        terminal: &'a mut Terminal,
        format: Format,
        unwrap: bool,
    ) -> Result<Option<Self>, Error> {
        Self::new_range(terminal, format, unwrap, 0, 0)
    }

    fn new_range(
        terminal: &'a mut Terminal,
        format: Format,
        unwrap: bool,
        first_row: u32,
        row_limit: u32,
    ) -> Result<Option<Self>, Error> {
        let mut handle = ptr::null_mut();
        // SAFETY: the helper resolves its selection against this exclusively borrowed
        // live terminal. Its stack selection is consumed by formatter construction.
        check(unsafe {
            alpaca_history_new(
                terminal.handle.as_ptr(),
                format.raw(),
                unwrap,
                first_row,
                row_limit,
                &mut handle,
            )
        })?;
        Ok(NonNull::new(handle).map(|handle| Self {
            handle,
            _terminal: terminal,
        }))
    }

    pub fn stream<W: Write>(&mut self, output: &mut W) -> Result<usize, Error> {
        self.write_bounded(output, MAX_OUTPUT)
    }

    fn write_bounded<W: Write>(&mut self, output: &mut W, limit: usize) -> Result<usize, Error> {
        let mut sink = Sink {
            output,
            written: 0,
            limit,
            error: None,
            panic: None,
        };
        let writer = Writer {
            write: write::<W>,
            userdata: ptr::addr_of_mut!(sink).cast(),
        };
        // SAFETY: the source and destination borrow remain live for the whole
        // synchronous call. The callback does not retain bytes or reenter C.
        let rc = unsafe { ghostty_formatter_format(self.handle.as_ptr(), writer) };
        if rc == IO_ERROR {
            if let Some(error) = sink.error {
                return Err(error);
            }
        }
        check(rc)?;
        Ok(sink.written)
    }

    // Baseline for bounded synthetic fixtures only. The SDK allocates the
    // full result before this code sees its size. The Rust wrapper never
    // copies the allocation and uses the same SDK to free it.
    pub fn allocated(&mut self) -> Result<Allocated, Error> {
        let mut buffer = Allocated {
            raw: ptr::null_mut(),
            len: 0,
        };
        // SAFETY: the format borrow is live and the output fields are writable.
        check(unsafe {
            ghostty_formatter_format_alloc(
                self.handle.as_ptr(),
                ptr::null(),
                &mut buffer.raw,
                &mut buffer.len,
            )
        })?;
        if buffer.len > isize::MAX as usize || (buffer.len != 0 && buffer.raw.is_null()) {
            return Err(Error::MissingHandle);
        }
        Ok(buffer)
    }
}

impl Drop for History<'_> {
    fn drop(&mut self) {
        // SAFETY: only this owner frees the formatter, before releasing the terminal borrow.
        unsafe { ghostty_formatter_free(self.handle.as_ptr()) }
    }
}

pub struct Allocated {
    raw: *mut u8,
    len: usize,
}

impl Allocated {
    pub fn bytes(&self) -> &[u8] {
        if self.len == 0 {
            return &[];
        }
        // SAFETY: allocated checked the pointer/length and this owner controls its lifetime.
        unsafe { slice::from_raw_parts(self.raw, self.len) }
    }
}

impl Drop for Allocated {
    fn drop(&mut self) {
        // SAFETY: this is the SDK allocation, released with the same default allocator.
        unsafe { ghostty_free(ptr::null(), self.raw, self.len) }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io;

    fn synthetic() -> Terminal {
        let mut terminal = Terminal::new(12, 3).unwrap();
        terminal.feed("e\u{301}界🤖<>&".as_bytes()).unwrap();
        terminal
            .feed(b"\x1b[1;38;2;10;20;30mABCDEFGHIJKLMNO\x1b[0m\r\n")
            .unwrap();
        terminal
            .feed(b"hard break\r\nrow two\r\nrow three\r\nvisible only")
            .unwrap();
        terminal
    }

    fn dump(term: &mut Terminal, format: Format, unwrap: bool) -> Vec<u8> {
        let mut formatter = History::new(term, format, unwrap).unwrap().unwrap();
        let mut bytes = Vec::new();
        assert_eq!(formatter.stream(&mut bytes), Ok(bytes.len()));
        assert_eq!(formatter.allocated().unwrap().bytes(), bytes);
        bytes
    }

    #[test]
    fn history_preserves_content_and_excludes_active_screen() {
        let mut terminal = synthetic();
        let plain = dump(&mut terminal, Format::Plain, true);
        let styled = dump(&mut terminal, Format::Vt, true);
        let html = dump(&mut terminal, Format::Html, true);
        let hard_wrap = dump(&mut terminal, Format::Plain, false);
        let plain = std::str::from_utf8(&plain).unwrap();
        assert!(
            plain.starts_with("e\u{301}界🤖<>&ABCDEFGHIJKLMNO"),
            "{plain:?}"
        );
        assert!(!plain.contains("visible only"), "{plain:?}");
        let hard_wrap = std::str::from_utf8(&hard_wrap).unwrap();
        assert!(
            hard_wrap.lines().count() > plain.lines().count(),
            "{hard_wrap:?}"
        );
        let styled = std::str::from_utf8(&styled).unwrap();
        assert!(styled.contains("38;2;10;20;30"), "{styled:?}");
        assert!(styled.contains("\x1b[1m"), "{styled:?}");
        let html = std::str::from_utf8(&html).unwrap();
        assert!(html.contains("&lt;&gt;&amp;"), "{html:?}");
        assert!(html.contains("font-weight"), "{html:?}");

        terminal.resize(8, 3).unwrap();
        let reflowed = dump(&mut terminal, Format::Plain, true);
        assert!(std::str::from_utf8(&reflowed)
            .unwrap()
            .starts_with("e\u{301}界🤖<>&ABCDEFGHIJKLMNO"));
        terminal.feed(b"\x1b[?1049hALT").unwrap();
        assert!(History::new(&mut terminal, Format::Plain, true)
            .unwrap()
            .is_none());
        terminal.feed(b"\x1b[?1049l").unwrap();
        assert_eq!(dump(&mut terminal, Format::Plain, true), reflowed);
    }

    #[test]
    fn bounded_export_rejects_partial_results_and_can_start_again() {
        struct Reject(usize);
        impl Write for Reject {
            fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
                if self.0 == 0 {
                    self.0 = bytes.len();
                    Ok(bytes.len())
                } else {
                    Err(io::ErrorKind::BrokenPipe.into())
                }
            }
            fn flush(&mut self) -> io::Result<()> {
                Ok(())
            }
        }

        let mut terminal = Terminal::new(80, 3).unwrap();
        terminal
            .feed(&b"0123456789abcdef\r\n".repeat(1200))
            .unwrap();
        let mut formatter = History::new(&mut terminal, Format::Plain, true)
            .unwrap()
            .unwrap();
        let mut writer = Reject(0);
        assert_eq!(
            formatter.stream(&mut writer),
            Err(Error::Writer(io::ErrorKind::BrokenPipe))
        );
        assert!(writer.0 > 0);
        assert_eq!(
            formatter.write_bounded(&mut Vec::new(), 16),
            Err(Error::ExportLimit)
        );
        assert!(formatter.stream(&mut io::sink()).unwrap() > 16);
    }

    #[test]
    fn writer_panic_is_contained_before_return_to_c() {
        struct Panic;
        impl Write for Panic {
            fn write(&mut self, _: &[u8]) -> io::Result<usize> {
                panic!("synthetic writer panic")
            }
            fn flush(&mut self) -> io::Result<()> {
                Ok(())
            }
        }
        let mut terminal = synthetic();
        let mut formatter = History::new(&mut terminal, Format::Plain, true)
            .unwrap()
            .unwrap();
        assert_eq!(formatter.stream(&mut Panic), Err(Error::WriterPanic));
    }

    #[test]
    fn full_compression_pass_preserves_export() {
        let mut terminal = Terminal::new(80, 24).unwrap();
        terminal.set_scrollback_budget(4_000_000).unwrap();
        terminal
            .feed(&b"\x1b[36mcompression fixture\x1b[0m\r\n".repeat(2400))
            .unwrap();
        let before = dump(&mut terminal, Format::Vt, true);
        terminal.compress_history().unwrap();
        assert_eq!(dump(&mut terminal, Format::Vt, true), before);
    }

    #[test]
    fn separate_history_windows_lose_formatter_state() {
        for format in [Format::Plain, Format::Vt, Format::Html] {
            let mut terminal = synthetic();
            let whole = dump(&mut terminal, format, true);
            let mut joined = Vec::new();
            let mut windows = 0;
            // The fixture is small. Each formatter owns just its selection,
            // and the Rust borrow ends before the next selection is resolved.
            for row in 0..16 {
                let Some(mut formatter) =
                    History::new_range(&mut terminal, format, true, row, 1).unwrap()
                else {
                    break;
                };
                formatter.stream(&mut joined).unwrap();
                windows += 1;
            }
            assert!(windows > 1);
            assert_ne!(joined, whole);
        }
    }

    #[test]
    fn fresh_ranges_follow_current_geometry_and_trimmed_history() {
        let mut terminal = synthetic();
        assert!(History::new_range(&mut terminal, Format::Plain, true, 0, 1)
            .unwrap()
            .is_some());
        terminal.resize(8, 3).unwrap();
        let mut range = History::new_range(&mut terminal, Format::Plain, true, 0, 1)
            .unwrap()
            .unwrap();
        assert!(range.stream(&mut io::sink()).unwrap() > 0);
        drop(range);
        terminal.set_scrollback_budget(0).unwrap();
        assert!(History::new_range(&mut terminal, Format::Plain, true, 0, 1)
            .unwrap()
            .is_none());
    }

    #[test]
    fn physical_page_windows_need_cross_page_linebreak_state() {
        let mut terminal = Terminal::new(80, 24).unwrap();
        terminal.set_scrollback_budget(12_000_000).unwrap();
        terminal.feed(&b"hard break\r\n".repeat(2400)).unwrap();
        terminal.feed(&[b'w'; 80].repeat(2400)).unwrap();
        terminal.feed(&b"\r\n".repeat(32)).unwrap();
        let whole = dump(&mut terminal, Format::Plain, true);
        let mut windows = Vec::new();
        let mut row = 0;
        loop {
            let mut end = 0;
            // SAFETY: this synchronous metadata lookup holds an exclusive
            // terminal borrow. The C helper returns a row, never a node.
            check(unsafe { alpaca_history_page_end(terminal.handle.as_ptr(), row, &mut end) })
                .unwrap();
            if end == row {
                break;
            }
            let mut bytes = Vec::new();
            let mut page = History::new_range(&mut terminal, Format::Plain, true, row, end - row)
                .unwrap()
                .unwrap();
            page.stream(&mut bytes).unwrap();
            windows.push(bytes);
            row = end;
        }
        assert!(windows.len() > 2);
        assert_ne!(windows.concat(), whole);
        assert_ne!(windows.join(&b'\n'), whole);
    }
}
