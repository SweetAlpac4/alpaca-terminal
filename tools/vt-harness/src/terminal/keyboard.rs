use super::{check, Error, Handle, Terminal};
use super::{
    ACTION_PRESS, ACTION_RELEASE, ACTION_REPEAT, KEY_A, KEY_C, KEY_UNKNOWN, KEY_UP, MOD_CTRL,
    MOD_SHIFT, OUT_OF_SPACE,
};
use std::ffi::c_void;
use std::ptr::{self, NonNull};
use std::time::Instant;

unsafe extern "C" {
    fn ghostty_key_encoder_new(allocator: *const c_void, out: *mut Handle) -> i32;
    fn ghostty_key_encoder_free(encoder: Handle);
    fn ghostty_key_encoder_setopt_from_terminal(encoder: Handle, terminal: Handle);
    fn ghostty_key_encoder_encode(
        encoder: Handle,
        event: Handle,
        buffer: *mut u8,
        capacity: usize,
        len: *mut usize,
    ) -> i32;
    fn ghostty_key_event_new(allocator: *const c_void, out: *mut Handle) -> i32;
    fn ghostty_key_event_free(event: Handle);
    fn ghostty_key_event_set_action(event: Handle, action: i32);
    fn ghostty_key_event_set_key(event: Handle, key: i32);
    fn ghostty_key_event_set_mods(event: Handle, mods: u16);
    fn ghostty_key_event_set_consumed_mods(event: Handle, mods: u16);
    fn ghostty_key_event_set_composing(event: Handle, composing: bool);
    fn ghostty_key_event_set_utf8(event: Handle, text: *const u8, len: usize);
    fn ghostty_key_event_set_unshifted_codepoint(event: Handle, codepoint: u32);
    fn alpaca_key_batch(
        encoder: Handle,
        event: Handle,
        term: Handle,
        count: usize,
        total: *mut usize,
    ) -> i32;
}

struct Keyboard {
    encoder: NonNull<c_void>,
    event: NonNull<c_void>,
}

#[derive(Debug, PartialEq)]
enum EncodeError {
    Library(Error),
    Space(usize),
    InvalidLength,
}

impl Keyboard {
    fn new() -> Result<Self, Error> {
        let mut encoder = ptr::null_mut();
        let mut event = ptr::null_mut();
        // SAFETY: writable handle slots and the verified SDK's default allocator.
        unsafe {
            check(ghostty_key_encoder_new(ptr::null(), &mut encoder))?;
            let encoder = NonNull::new(encoder).ok_or(Error::MissingHandle)?;
            let result = check(ghostty_key_event_new(ptr::null(), &mut event))
                .and_then(|()| NonNull::new(event).ok_or(Error::MissingHandle));
            match result {
                Ok(event) => Ok(Self { encoder, event }),
                Err(err) => {
                    ghostty_key_encoder_free(encoder.as_ptr());
                    Err(err)
                }
            }
        }
    }

    fn set(&mut self, fixture: &Fixture) {
        // SAFETY: this owner holds the only live event. Text comes from a
        // static fixture and outlives any borrows made by libghostty-vt.
        let event = self.event.as_ptr();
        let base = match fixture.key {
            KEY_A => u32::from('a'),
            KEY_C => u32::from('c'),
            _ => 0,
        };
        unsafe {
            ghostty_key_event_set_action(event, fixture.action);
            ghostty_key_event_set_key(event, fixture.key);
            ghostty_key_event_set_mods(event, fixture.mods);
            ghostty_key_event_set_consumed_mods(event, fixture.consumed);
            ghostty_key_event_set_composing(event, fixture.composing);
            ghostty_key_event_set_utf8(event, fixture.text.as_ptr(), fixture.text.len());
            ghostty_key_event_set_unshifted_codepoint(event, base);
        }
    }

    fn snapshot(&mut self, terminal: &Terminal) {
        // SAFETY: both handles are live and thread-confined. The SDK copies
        // options from the terminal synchronously; it retains no pointer.
        unsafe {
            ghostty_key_encoder_setopt_from_terminal(
                self.encoder.as_ptr(),
                terminal.handle.as_ptr(),
            )
        }
    }

    fn encode<'b>(&mut self, bytes: &'b mut [u8]) -> Result<&'b [u8], EncodeError> {
        let mut len = 0;
        // SAFETY: live event and encoder, caller-owned buffer and output slot.
        let rc = unsafe {
            ghostty_key_encoder_encode(
                self.encoder.as_ptr(),
                self.event.as_ptr(),
                bytes.as_mut_ptr(),
                bytes.len(),
                &mut len,
            )
        };
        if rc == OUT_OF_SPACE {
            return Err(EncodeError::Space(len));
        }
        check(rc).map_err(EncodeError::Library)?;
        bytes.get(..len).ok_or(EncodeError::InvalidLength)
    }
}

impl Drop for Keyboard {
    fn drop(&mut self) {
        // SAFETY: both handles have one owner and were allocated by this SDK.
        unsafe {
            ghostty_key_event_free(self.event.as_ptr());
            ghostty_key_encoder_free(self.encoder.as_ptr());
        }
    }
}

pub fn check_fixture() -> Result<(), String> {
    let mut terminal = Terminal::new(80, 24).map_err(|e| format!("{e:?}"))?;
    let mut keyboard = Keyboard::new().map_err(|e| format!("{e:?}"))?;
    let fixtures: &[Fixture] = &[
        Fixture::key(b"", ACTION_PRESS, KEY_UP, b"\x1b[A"),
        Fixture::key(b"\x1b[?1h", ACTION_PRESS, KEY_UP, b"\x1bOA"),
        Fixture::key(b"\x1b[?1l", ACTION_PRESS, KEY_UP, b"\x1b[A"),
        Fixture {
            mods: MOD_CTRL as u16,
            ..Fixture::text(b"", ACTION_PRESS, KEY_C, "c", b"\x03")
        },
        Fixture::text(b"\x1b[>11u", ACTION_PRESS, KEY_A, "a", b"\x1b[97u"),
        Fixture::text(b"", ACTION_REPEAT, KEY_A, "a", b"\x1b[97;1:2u"),
        Fixture::text(b"", ACTION_RELEASE, KEY_A, "a", b"\x1b[97;1:3u"),
        Fixture {
            composing: true,
            ..Fixture::text(b"", ACTION_PRESS, KEY_A, "a", b"")
        },
        Fixture::text(b"", ACTION_PRESS, KEY_UNKNOWN, "û", "û".as_bytes()),
        Fixture::text(b"", ACTION_RELEASE, KEY_UNKNOWN, "û", b""),
        Fixture::text(b"\x1b[<u", ACTION_RELEASE, KEY_A, "a", b""),
        Fixture {
            mods: MOD_SHIFT as u16,
            consumed: MOD_SHIFT as u16,
            ..Fixture::text(b"", ACTION_PRESS, KEY_A, "A", b"A")
        },
    ];
    for fixture in fixtures {
        terminal.feed(fixture.mode).map_err(|e| format!("{e:?}"))?;
        keyboard.snapshot(&terminal);
        keyboard.set(fixture);
        let mut output = [0; 64];
        let actual = keyboard.encode(&mut output).map_err(|e| format!("{e:?}"))?;
        if actual != fixture.expected {
            return Err(format!(
                "key {} action {}: {actual:?} != {:?}",
                fixture.key, fixture.action, fixture.expected
            ));
        }
    }
    Ok(())
}

struct Fixture {
    mode: &'static [u8],
    action: i32,
    key: i32,
    mods: u16,
    consumed: u16,
    composing: bool,
    text: &'static str,
    expected: &'static [u8],
}

impl Fixture {
    fn key(mode: &'static [u8], action: i32, key: i32, expected: &'static [u8]) -> Self {
        Self::text(mode, action, key, "", expected)
    }

    fn text(
        mode: &'static [u8],
        action: i32,
        key: i32,
        text: &'static str,
        expected: &'static [u8],
    ) -> Self {
        Self {
            mode,
            action,
            key,
            mods: 0,
            consumed: 0,
            composing: false,
            text,
            expected,
        }
    }
}

pub fn measure() -> Result<(), String> {
    check_fixture()?;
    let mut terminal = Terminal::new(80, 24).map_err(|e| format!("{e:?}"))?;
    terminal.feed(b"\x1b[>11u").map_err(|e| format!("{e:?}"))?;
    let mut keyboard = Keyboard::new().map_err(|e| format!("{e:?}"))?;
    keyboard.set(&Fixture::text(b"", ACTION_PRESS, KEY_A, "a", b"\x1b[97u"));
    keyboard.snapshot(&terminal);
    let cases = [
        ("c-cached", false, false),
        ("rust-cached", true, false),
        ("c-refresh", false, true),
        ("rust-refresh", true, true),
    ];
    let count = 200_000;
    for index in 0..12 {
        for offset in 0..cases.len() {
            let (name, rust, refresh) = cases[(index + offset) % cases.len()];
            let start = Instant::now();
            let bytes = if rust {
                let mut bytes = 0;
                let mut buf = [0; 64];
                for _ in 0..count {
                    if refresh {
                        keyboard.snapshot(&terminal);
                    }
                    bytes += keyboard
                        .encode(&mut buf)
                        .map_err(|e| format!("{e:?}"))?
                        .len();
                }
                bytes
            } else {
                let mut bytes = 0;
                // SAFETY: the two handles outlive the synchronous C loop.
                // A null terminal means reuse the options already copied.
                let term = if refresh {
                    terminal.handle.as_ptr()
                } else {
                    ptr::null_mut()
                };
                check(unsafe {
                    alpaca_key_batch(
                        keyboard.encoder.as_ptr(),
                        keyboard.event.as_ptr(),
                        term,
                        count,
                        &mut bytes,
                    )
                })
                .map_err(|e| format!("{e:?}"))?;
                bytes
            };
            let elapsed = start.elapsed().as_nanos();
            if bytes != count * b"\x1b[97u".len() {
                return Err("encoder byte count differs".into());
            }
            println!(
                r#"{{"trial":{},"order":{},"path":"{name}","calls":{count},"bytes":{bytes},"ns":{elapsed}}}"#,
                index + 1,
                offset + 1
            );
        }
    }
    Ok(())
}

#[test]
fn matches_zig_key_fixtures() {
    check_fixture().unwrap();
}

#[test]
fn short_destination_reports_required_length() {
    let mut keyboard = Keyboard::new().unwrap();
    let mut terminal = Terminal::new(80, 24).unwrap();
    terminal.feed(b"\x1b[>11u").unwrap();
    keyboard.snapshot(&terminal);
    keyboard.set(&Fixture::text(b"", ACTION_PRESS, KEY_A, "a", b"\x1b[97u"));
    assert_eq!(keyboard.encode(&mut [0; 2]), Err(EncodeError::Space(5)));
    assert_eq!(keyboard.encode(&mut [0; 5]).unwrap(), b"\x1b[97u");
}
