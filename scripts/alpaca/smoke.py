#!/usr/bin/env python3
"""Run with xvfb-run -a dbus-run-session -- python3 scripts/alpaca/smoke.py BIN."""

import argparse
import base64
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


def require_xvfb():
    # Never read a desktop screenshot. Match the local X server PID, display
    # and authentication file that xvfb-run assigned to this test.
    display = os.environ.get("DISPLAY", "")
    if re.fullmatch(r":[0-9]+", display):
        pid = int(Path(f"/tmp/.X{display[1:]}-lock").read_text())
        proc = Path("/proc") / str(pid)
        argv = (proc / "cmdline").read_bytes().split(b"\0")
        if (proc.stat().st_uid == os.getuid()
                and (proc / "exe").resolve().name == "Xvfb"
                and display.encode() in argv and b"-auth" in argv
                and argv[argv.index(b"-auth") + 1] == os.fsencode(os.environ["XAUTHORITY"])):
            return
    raise RuntimeError("requires a private xvfb-run display")


def check_reply(request, expected):
    sys.stdout.buffer.write(request)
    sys.stdout.buffer.flush()
    response = b""
    deadline = time.monotonic() + 5
    while len(response) < len(expected):
        left = deadline - time.monotonic()
        if left <= 0 or not select.select([0], [], [], left)[0]:
            break
        part = os.read(0, len(expected) - len(response))
        if not part:
            break
        response += part
    if response != expected:
        raise RuntimeError(f"expected {expected!r}, received {response!r}")


def count_spans(frame, color):
    # In packed RGB, a red run shifted one byte can look blue or green.
    pattern = color * 8
    offset = count = 0
    while (start := frame.find(pattern, offset)) >= 0:
        if start % 3 == 0:
            count += 1
            offset = start + len(pattern)
        else:
            offset = start + 1
    return count


def pixels(expect_image):
    # Require solid spans. A few matching pixels in a window decoration
    # should never pass. Retain only counts, never screenshot files.
    require_xvfb()
    colors = [bytes.fromhex(code) for code in ("00ffff", "ff0000", "00ff00")]
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        frame = subprocess.check_output(
            ["import", "-silent", "-window", "root", "-depth", "8", "rgb:-"],
            timeout=5,
        )
        cyan, red, green = [count_spans(frame, color) for color in colors]
        if expect_image:
            passed = min(red, green) >= 30 and cyan == 0
        else:
            passed = cyan >= 30 and max(red, green) == 0
        if passed:
            return dict(cyan=cyan, red=red, green=green)
        time.sleep(0.1)
    raise RuntimeError(f"image={expect_image}, 8-pixel spans {(cyan, red, green)}")


def probe():
    # Run in the application's PTY. Fence each state change with a reply,
    # then independently wait for the visible frame to catch up.
    check_reply(b"\x1b[?25l\x1b[2J\x1b[H" + "A\u0301界😀".encode() + b"\x1b[6n", b"\x1b[1;6R")
    check_reply(b"\x1b[>1u\x1b[?u", b"\x1b[?1u")
    check_reply(b"\x1b[<u\x1b[?u", b"\x1b[?0u")
    check_reply(b"\x1b[?1000h\x1b[?1000$p", b"\x1b[?1000;1$y")
    check_reply(b"\x1b[?1000l\x1b[?1000$p", b"\x1b[?1000;2$y")
    check_reply(b"\x1b[3;2H\x1b[48;2;0;255;255m" + b" " * 16 + b"\x1b[0m\x1b[6n", b"\x1b[3;18R")
    primary = pixels(False)
    check_reply(b"\x1b[?1049h\x1b[2;2H\x1b[6n", b"\x1b[2;2R")
    # Uncompressed RGB, 24 rows of red and green halves, one APC payload.
    image = (b"\xff\0\0" * 12 + b"\0\xff\0" * 12) * 24
    check_reply(
        b"\x1b_Ga=T,i=28,f=24,s=24,v=24,c=12,r=6;" + base64.b64encode(image) + b"\x1b\\",
        b"\x1b_Gi=28;OK\x1b\\",
    )
    alternate = pixels(True)
    check_reply(b"\x1b[?1049l\x1b[6n", b"\x1b[3;18R")
    restored = pixels(False)
    return dict(primary=primary, kitty=alternate, restored=restored)


def child(report):
    saved = termios.tcgetattr(0)
    try:
        tty.setraw(0)
        result = probe()
    except Exception as error:
        # Some applications keep the surface open on a failed command.
        # Propagate the failure to the harness outside the terminal.
        result = {"error": repr(error)}
    finally:
        termios.tcsetattr(0, termios.TCSANOW, saved)
    report.write_text(json.dumps(result))


def run(binary, home):
    require_xvfb()
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GHOSTTY_", "ALPACA_", "WAYLAND_DISPLAY"))}
    env.update(HOME=str(home), GDK_BACKEND="x11", XDG_SESSION_TYPE="x11",
               LIBGL_ALWAYS_SOFTWARE="1", GSETTINGS_BACKEND="memory")
    for name in ("CONFIG_HOME", "CACHE_HOME", "STATE_HOME", "DATA_HOME", "RUNTIME_DIR"):
        folder = home / name
        folder.mkdir(mode=0o700)
        env["XDG_" + name] = str(folder)
    report = home / "result.json"
    subprocess.run(
        [binary, "--gtk-single-instance=false", "--window-width=80", "--window-height=24",
         "-e", sys.executable, "-I", "-S", Path(__file__).resolve(), "--child", report],
        cwd=home, env=env, stdin=subprocess.DEVNULL, check=True, timeout=60,
    )
    result = json.loads(report.read_text())
    if "error" in result:
        raise RuntimeError(result["error"])
    print(json.dumps(dict(binary=binary.name, exit_status=0, spans=result)))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--child":
        child(Path(sys.argv[2]))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("binary", type=Path)
        args = parser.parse_args()
        with tempfile.TemporaryDirectory() as temp:
            run(args.binary.absolute(), Path(temp))
