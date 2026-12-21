#!/usr/bin/env python3
"""Brief native Wayland launch. No screen capture or desktop input."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import termios
import time
import tty

from benchmark import isolated_env
from smoke import check_reply


def probe(report):
    saved = termios.tcgetattr(0)
    try:
        tty.setraw(0)
        check_reply(b"\x1b[2J\x1b[H\x1b[38;2;51;214;181mAlpaca Terminal\x1b[0m\x1b[6n",
                    b"\x1b[1;16R")
        time.sleep(1)
        report.write_text("ok")
    finally:
        termios.tcsetattr(0, termios.TCSANOW, saved)


def launch(binary, home):
    if not os.getenv("WAYLAND_DISPLAY"):
        raise SystemExit("Requires a Wayland session")
    env = isolated_env(home)
    env.pop("DISPLAY", None)
    env.update(GDK_BACKEND="wayland", GSETTINGS_BACKEND="memory", GTK_A11Y="none")
    report = home / "result"
    bus = Path(__file__).with_name("session.conf").resolve()
    proc = subprocess.run(["dbus-run-session", f"--config-file={bus}", "--", binary,
                           "--title=Alpaca Terminal test", "--gtk-single-instance=false",
                           "--window-width=44", "--window-height=8", "-e", sys.executable,
                           "-B", "-E", "-s", "-S", Path(__file__).resolve(), "--child", report],
                          cwd=home, env=env, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE,
                          check=True, timeout=20, text=True)
    lines = [line for line in proc.stderr.splitlines() if "loaded OpenGL" in line or "EGL vendor" in line]
    if not any("loaded OpenGL" in line for line in lines) or report.read_text() != "ok":
        raise RuntimeError("OpenGL or PTY verification failed")
    print(json.dumps(dict(binary=binary.name, backend="wayland", graphics=lines,
                          cursor_reply=True, exit_status=proc.returncode)))


if __name__ == "__main__":
    if sys.argv[1] == "--child":
        probe(Path(sys.argv[2]))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            launch(Path(sys.argv[1]).absolute(), Path(tmp))
