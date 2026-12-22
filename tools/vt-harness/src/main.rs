mod terminal;

use std::io::{self, Read};
use terminal::{Error, Terminal};

#[derive(Debug, PartialEq)]
struct Trace {
    primary: [u16; 2],
    alternate: [u16; 2],
    restored: [u16; 2],
    resized: [u16; 2],
    size: [u16; 2],
    replies: Vec<u8>,
}

fn fixture() -> Result<Trace, Error> {
    let mut t = Terminal::new(80, 24)?;
    t.feed(&[b"\x1b[2J\x1b[H".as_slice(), &[b'x'; 41], b"\xe7"].concat())?;
    t.feed(b"\x95\x8c\x1b[6n")?;
    let primary = t.cursor()?;
    t.feed(b"\x1b[?1049h\x1b[4;5H\x1b[6n")?;
    let alternate = t.cursor()?;
    t.feed(b"\x1b[?1049l")?;
    let restored = t.cursor()?;
    t.resize(32, 24)?;
    t.feed(b"\x1b[6n")?;
    Ok(Trace {
        primary,
        alternate,
        restored,
        resized: t.cursor()?,
        size: t.size()?,
        replies: t.replies().to_vec(),
    })
}

fn hex(bytes: &[u8]) -> String {
    use std::fmt::Write;
    let mut text = String::with_capacity(2 * bytes.len());
    for byte in bytes {
        write!(text, "{byte:02x}").unwrap();
    }
    text
}

fn main() -> Result<(), String> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if args.is_empty() {
        let r = fixture().map_err(|e| format!("{e:?}"))?;
        // A processing error returns early from feed or resize.
        println!(
            r#"{{"primary":{:?},"alternate":{:?},"restored":{:?},"resized":{:?},"size":{:?},"processing_error":false,"replies_hex":"{}"}}"#,
            r.primary,
            r.alternate,
            r.restored,
            r.resized,
            r.size,
            hex(&r.replies)
        );
    } else if args.len() == 1 && args[0] == "--stdin" {
        let mut bytes = Vec::new();
        io::stdin()
            .take(65537)
            .read_to_end(&mut bytes)
            .map_err(|e| e.to_string())?;
        if bytes.len() > 65536 {
            return Err("input exceeds 65536 bytes".into());
        }
        let mut t = Terminal::new(80, 24).map_err(|e| format!("{e:?}"))?;
        t.feed(&bytes).map_err(|e| format!("{e:?}"))?;
        println!(
            r#"{{"cursor":{:?},"replies_hex":"{}"}}"#,
            t.cursor().map_err(|e| format!("{e:?}"))?,
            hex(t.replies())
        );
    } else if args.len() == 1 && args[0] == "--input-check" {
        terminal::keyboard::check_fixture()?;
        println!(r#"{{"keyboard_fixture":"passed"}}"#);
    } else if args.len() == 1 && args[0] == "--input-benchmark" {
        terminal::keyboard::measure()?;
    } else {
        return Err(
            "usage: alpaca-vt-harness [--stdin | --input-check | --input-benchmark]".into(),
        );
    }
    Ok(())
}

#[test]
fn matches_pinned_c_fixture() {
    assert_eq!(
        fixture().unwrap(),
        Trace {
            primary: [43, 0],
            alternate: [4, 3],
            restored: [43, 0],
            resized: [11, 1],
            size: [32, 24],
            replies: b"\x1b[1;44R\x1b[4;5R\x1b[2;12R".to_vec(),
        }
    );
}
