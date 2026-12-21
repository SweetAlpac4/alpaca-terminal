#!/usr/bin/env python3
"""Exercise real X11 mouse, key, selection and clipboard events under x11.sh."""
import json
import os
from pathlib import Path
import re
import select
import subprocess
import sys
import tempfile
import termios
import time
import tty

from benchmark import isolated_env
from smoke import require_xvfb


def xdo(*args):
    return subprocess.check_output(["xdotool", *args], timeout=5, text=True).strip()


def read_match(pattern):
    data = b""
    while len(data) < 256 and select.select([0], [], [], 2)[0]:
        data += os.read(0, 128)
        if re.search(pattern, data):
            return data.decode("ascii")
    raise RuntimeError(f"Expected {pattern!r}, got {data!r}")


def probe(report):
    require_xvfb()
    saved = termios.tcgetattr(0)
    try:
        tty.setraw(0)
        time.sleep(.6)
        (window,) = xdo("search", "--onlyvisible", "--pid", str(os.getppid())).splitlines()
        xdo("windowfocus", "--sync", window)
        os.write(1, b"\x1b[?1000h\x1b[?1006h")
        time.sleep(.2)
        xdo("mousemove", "--window", window, "150", "180", "click", "1")
        mouse = read_match(rb"\x1b\[<0;\d+;\d+M\x1b\[<0;\d+;\d+m")
        os.write(1, b"\x1b[?1000l\x1b[?1006l\x1b[>8u")
        time.sleep(.2)
        xdo("key", "a")
        key = read_match(rb"\x1b\[97u")
        os.write(1, b"\x1b[<u\x1b[2J\x1b[HAlpaca-selection")
        time.sleep(.2)
        xdo("key", "--delay", "100", "ctrl+shift+a", "ctrl+shift+c")
        time.sleep(.25)
        copied = subprocess.check_output(["xclip", "-selection", "clipboard", "-o"], timeout=3)
        if copied.strip() != b"Alpaca-selection":
            raise RuntimeError("clipboard mismatch")
        xdo("key", "ctrl+shift+v")
        read_match(b"Alpaca-selection")
        result = dict(mouse=mouse, key=key, selection_copy_paste=True)
    except Exception as exc:
        result = dict(error=repr(exc))
    finally:
        termios.tcsetattr(0, termios.TCSANOW, saved)
    report.write_text(json.dumps(result))


def run(binary, home):
    require_xvfb()
    report = home / "result"
    env = isolated_env(home)
    env["XDG_RUNTIME_DIR"] = str(home)
    subprocess.run([binary, "--gtk-single-instance=false", "--keybind=ctrl+shift+a=select_all",
                    "-e", sys.executable, "-B", "-E", "-s", "-S", Path(__file__).resolve(),
                    "--child", report], cwd=home, env=env, timeout=25, check=True)
    result = json.loads(report.read_text())
    if "error" in result:
        raise RuntimeError(result["error"])
    print(json.dumps(dict(binary=binary.name, **result)))


if __name__ == "__main__":
    if sys.argv[1] == "--child":
        probe(Path(sys.argv[2]))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            run(Path(sys.argv[1]).absolute(), Path(tmp))
