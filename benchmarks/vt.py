#!/usr/bin/env python3
"""Exercise the pinned Linux libghostty-vt C ABI directly, without compiling."""
import argparse
import ctypes as c
import hashlib
import json
from pathlib import Path

# Ghostty 83fb95624, include/ghostty/vt/{terminal,types}.h on x86-64.
WRITE_PTY = 1
COLS, ROWS, CURSOR_X, CURSOR_Y, PROCESSING_ERROR = 1, 2, 3, 4, 33
pointer, u16, u32 = c.c_void_p, c.c_uint16, c.c_uint32
WritePty = c.CFUNCTYPE(None, pointer, pointer, pointer, c.c_size_t)


def check(rc):
    if rc != 0:
        raise ValueError(f"unexpected GhosttyResult {rc}")


def run(prefix):
    path = (prefix / "lib/libghostty-vt.so").resolve(strict=True)
    lib = c.CDLL(str(path))

    def api(name, result_type, *args):
        fn = getattr(lib, "ghostty_terminal_" + name)
        fn.argtypes, fn.restype = args, result_type
        return fn

    create = api("new", c.c_int, pointer, c.POINTER(pointer), u16, u16)
    destroy = api("free", None, pointer)
    set_option = api("set", c.c_int, pointer, c.c_int, pointer)
    get = api("get", c.c_int, pointer, c.c_int, pointer)
    resize = api("resize", c.c_int, pointer, u16, u16, u32, u32)
    write = api("vt_write", None, pointer, c.c_char_p, c.c_size_t)
    replies = bytearray()

    @WritePty
    def copy_reply(_term, _userdata, data, length):
        replies.extend(c.string_at(data, length))

    term = pointer()

    def read(key, output_type=u16):
        out = output_type()
        check(get(term, key, c.byref(out)))
        return out.value

    def position():
        return [read(CURSOR_X), read(CURSOR_Y)]

    def feed(data):
        write(term, data, len(data))

    check(create(None, c.byref(term), 80, 24))
    try:
        check(set_option(term, WRITE_PTY, c.cast(copy_reply, pointer)))
        # Deliberately split a multibyte codepoint across two writes.
        feed(b"\x1b[2J\x1b[H" + b"x" * 41 + b"\xe7")
        feed(b"\x95\x8c\x1b[6n")
        before = position()
        feed(b"\x1b[?1049h\x1b[4;5H\x1b[6n")
        alternate = position()
        feed(b"\x1b[?1049l")
        restored = position()
        check(resize(term, 32, 24, 9, 18))
        feed(b"\x1b[6n")
        state = dict(primary=before, alternate=alternate, restored=restored,
                     resized=position(), size=[read(COLS), read(ROWS)],
                     processing_error=read(PROCESSING_ERROR, c.c_bool),
                     replies=replies.decode("ascii"))
        expected = dict(primary=[43, 0], alternate=[4, 3], restored=[43, 0],
                        resized=[11, 1], size=[32, 24], processing_error=False,
                        replies="\x1b[1;44R\x1b[4;5R\x1b[2;12R")
        if state != expected:
            raise ValueError(state)
        check(set_option(term, WRITE_PTY, None))
        with path.open("rb") as stream:
            print(json.dumps(dict(state=state, sha256=hashlib.file_digest(stream, "sha256").hexdigest())))
    finally:
        destroy(term)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", type=Path, help="trusted x86-64 private prefix for the pinned version")
    run(parser.parse_args().prefix)
