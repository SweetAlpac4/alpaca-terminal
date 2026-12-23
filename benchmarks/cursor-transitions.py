#!/usr/bin/env python3
"""Check cursor visibility, focus, composition and key delivery in private Sway."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import select
import socket
import subprocess
import sys
import tempfile
import time
import tty

import native
from lifecycle import guard

MAGENTA = b"\xff\0\xff" * 3
SECOND = b"\0\xff\xff" * 3


def child():
    tty.setraw(0)
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as channel:
        path = str(os.getpid())
        channel.bind(path)
        channel.sendto(f"ready:{path}".encode(), "controller")
        while True:
            ready, _, _ = select.select((channel, 0), (), ())
            if channel in ready:
                data = channel.recv(4096)
                if data == b"quit":
                    return
                os.write(1, data)
            if 0 in ready:
                data = os.read(0, 256)
                if not data:
                    return
                channel.sendto(f"{path}:{time.monotonic_ns()}:{data.hex()}".encode(), "controller")


def exercise(binary, home, emit, ime=False):
    command = f"direct:{sys.executable} -B {Path(__file__).resolve()} --child"
    env = native.isolated_env(home)
    env["GTK_IM_MODULE"] = "gtk-im-context-simple"
    bindings = {
        "ctrl+alt+h": "goto_split:left", "ctrl+alt+l": "goto_split:right",
        "ctrl+alt+j": "close_surface",
    }
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as control:
        control.bind(str(home / "controller"))
        control.settimeout(8)
        proc = subprocess.Popen([
            binary, *native.FLAGS, "--shell-integration=none", "--background=000000",
            "--cursor-color=ff00ff", "--confirm-close-surface=false", f"--command={command}",
            *(f"--keybind={key}={action}" for key, action in bindings.items()),
        ], env=env, cwd=home, stdin=subprocess.DEVNULL)

        def opened():
            msg = control.recv(4096)
            native.check(msg.startswith(b"ready:"), "expected a new PTY")
            return home / msg.split(b":")[1].decode()

        def send(path, data):
            control.sendto(data, str(path))

        def key(symbol, *modifiers):
            if os.environ["GDK_BACKEND"] == "x11":
                displays = Path(os.environ["XDG_RUNTIME_DIR"]) / "displays"
                native.check(displays.read_text().splitlines()[2] == os.environ["DISPLAY"],
                             "XWayland display mismatch")
                native.check(int(native.run("xdotool", "getwindowfocus", "getwindowpid")) ==
                             proc.pid, "unexpected XWayland focus")
                native.run("xdotool", "key",
                           "+".join((*modifiers, symbol)))
            else:
                keys = [arg for modifier in modifiers for arg in ("-M", modifier)]
                native.run("wtype", "-s", "100" if modifiers else "1",
                           *keys, "-k", symbol, "-s", "80")

        def pixels(phase, pattern, *expected):
            time.sleep(.7)
            seen = set()
            deadline = time.monotonic() + 1.55
            while time.monotonic() < deadline:
                seen.add(pattern in native.frame())
                time.sleep(.06)
            native.check(not expected or seen in expected,
                         f"{phase}: cursor observations {seen}")
            emit("pixels", phase=phase, observed=sorted(seen))

        def received(expected, path):
            sender, stamp, data = control.recv(4096).split(b":", 2)
            native.check(sender.decode() == path.name, f"key reached PTY {sender!r}")
            native.check(bytes.fromhex(data.decode()) == expected, f"unexpected PTY bytes {data!r}")
            return int(stamp)

        active = b"\033[?25h\033[1 q\033[H"
        hidden = b"\033[?25l"

        def composition(path):
            send(path, b"\033[?25h\033[2 q")
            time.sleep(.65)
            before = native.frame()
            if os.environ["GDK_BACKEND"] == "wayland":
                native.run("wtype", "-s", "120", "-k", "Multi_key",
                           "-s", "50", "-k", "apostrophe", "-s", "80")
                finish, committed = "e", "é"
            else:
                key("u", "ctrl", "shift")
                for symbol in "3bb":
                    key(symbol)
                finish, committed = "Return", "λ"
            time.sleep(.35)
            native.check(native.frame() != before, "preedit did not change the frame")
            native.check(not select.select([control], [], [], .1)[0],
                         "text reached PTY before commit")
            # Select a blinking cursor during preedit, then leave its mode
            # unchanged so the preedit transition must resume the timer.
            send(path, b"\033[1 q")
            time.sleep(.7)
            key(finish)
            received(committed.encode(), path)
            emit("ime", preedit_visible=True, committed=committed)
            if os.environ["GDK_BACKEND"] == "x11":
                pixels("cursor_after_commit", MAGENTA, {False, True})
            else:
                # The private Wayland keyboard can leave the current
                # surface unfocused. The separate idle fixture verifies
                # blink rearming after Wayland visibility transitions.
                pixels("cursor_after_commit", MAGENTA, {False, True}, {True})

        try:
            first = opened()
            send(first, active)
            pixels("initial", MAGENTA, {False, True})
            if ime:
                composition(first)
                send(first, b"quit")
                native.check(proc.wait(timeout=10) == 0, "terminal did not exit")
                emit("exit", children=1)
                return

            send(first, b"\033[?1049h\033[3 q\033[?25h")
            pixels("alternate_blinking_underline", MAGENTA, {False, True})
            send(first, b"\033[?1049l" + active)

            key("t", "ctrl", "shift")
            tab = opened()
            send(tab, hidden)
            pixels("inactive_tab", MAGENTA, {False})
            key("w", "ctrl", "shift")
            time.sleep(.6)
            key("x")
            received(b"x", first)
            send(first, active)
            pixels("restored_tab", MAGENTA, {False, True}, {True})
            key("o", "ctrl", "shift")
            split = opened()
            send(split, b"\033]12;#00ffff\033\\" + active)
            pixels("right_split", SECOND)
            key("x")
            received(b"x", split)
            pixels("unfocused_left", MAGENTA)
            key("h", "ctrl", "alt")
            time.sleep(.5)
            key("x")
            received(b"x", first)
            pixels("left_split", MAGENTA)
            pixels("unfocused_right", SECOND)
            key("l", "ctrl", "alt")
            time.sleep(.5)
            key("j", "ctrl", "alt")
            pixels("restored_split", MAGENTA)

            send(first, b"\033[2 q")
            latencies = []
            for _ in range(16):
                guard()
                start = time.monotonic_ns()
                key("x")
                latencies.append(received(b"x", first) - start)
            emit("key_to_pty", ns=latencies)
            send(first, b"quit")
            native.check(proc.wait(timeout=10) == 0, "terminal did not exit")
            for child_path in (first, tab, split):
                native.check(not Path("/proc", child_path.name).exists(), "PTY child survived")
            emit("exit", children=3)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binaries", type=Path, nargs=2)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ime", action="store_true")
    args = parser.parse_args()
    native.private()
    candidates = list(zip(("reference", "candidate"), map(Path.resolve, args.binaries)))
    with args.output.open("x") as log:
        for pair, order in enumerate((candidates, reversed(candidates)), 1):
            for label, binary in order:
                def emit(event, **fields):
                    print(json.dumps(dict(pair=pair, label=label, event=event, **fields)),
                          file=log, flush=True)

                with binary.open("rb") as stream:
                    emit("binary", sha256=hashlib.file_digest(stream, "sha256").hexdigest(),
                         backend=os.environ["GDK_BACKEND"])
                with tempfile.TemporaryDirectory() as tmp:
                    exercise(binary, Path(tmp), emit, args.ime)


if __name__ == "__main__":
    if sys.argv[1:] == ["--child"]:
        child()
    else:
        main()
