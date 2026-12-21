#!/usr/bin/env python3
"""Use scripts/alpaca/x11.sh python3 -B scripts/alpaca/surfaces.py BASE CANDIDATE --output FILE."""

import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import tty

from benchmark import FLAGS, isolated_env, sample
from smoke import check_reply, require_xvfb


def child():
    # Only the test command runs in each PTY, including new tabs and splits.
    home = Path(os.environ["HOME"])
    pid = os.getpid()

    # Consume both events synchronously. A Python SIGHUP handler may be
    # deferred indefinitely while sigwait is waiting only for SIGWINCH.
    events = {signal.SIGWINCH, signal.SIGHUP}
    signal.pthread_sigmask(signal.SIG_BLOCK, events)
    tty.setraw(0)
    # The original text is written once. Check the cursor again after each
    # resize to distinguish reflow from just changing the PTY geometry.
    os.write(1, b"\x1b[2J\x1b[H" + b"X" * 113)
    while True:
        cols, rows = os.get_terminal_size(1)
        row, col = divmod(113, cols)
        check_reply(b"\x1b[6n", f"\x1b[{row + 1};{col + 1}R".encode())
        report = home / f"{pid}.tmp"
        report.write_text(json.dumps(dict(tty=os.ttyname(0), cols=cols, rows=rows)))
        report.replace(home / f"{pid}.pty")
        if signal.sigwait(events) == signal.SIGHUP:
            (home / f"{pid}.hup").touch()
            return


def xdo(*args):
    return subprocess.check_output(["xdotool", *args], timeout=5, text=True).strip()


def live_children(home):
    return {int(p.stem): json.loads(p.read_text()) for p in home.glob("*.pty")
            if Path("/proc", p.stem).exists()}


def run(binary, home, emit):
    require_xvfb()
    env = isolated_env(home)
    for key in ("WAYLAND_DISPLAY", "ENV", "BASH_ENV", "ZDOTDIR"):
        env.pop(key, None)
    runtime = home / "runtime"
    runtime.mkdir(mode=0o700)
    env.update(XDG_RUNTIME_DIR=str(runtime), SHELL="/bin/sh", GDK_BACKEND="x11",
               LIBGL_ALWAYS_SOFTWARE="1", XDG_SESSION_TYPE="x11", GSETTINGS_BACKEND="memory")
    command = f"direct:{sys.executable} -B -E -s -S {Path(__file__).resolve()} --child"
    # Linux Ctrl+Shift+W closes the whole tab. Bind a separate pane action.
    flags = [*FLAGS, "--shell-integration=none", "--confirm-close-surface=false",
             "--keybind=ctrl+shift+x=close_surface", f"--command={command}"]
    process = subprocess.Popen([binary, *flags], env=env, cwd=home, stdin=subprocess.DEVNULL)

    def measure(event, count, key=None):
        if key:
            xdo("windowfocus", "--sync", window, "key", "--clearmodifiers", key)
        deadline = time.monotonic() + 20
        while len(live_children(home)) != count:
            if process.poll() is not None or time.monotonic() >= deadline:
                raise RuntimeError(f"{event}: expected {count} PTYs, got {live_children(home)}")
            time.sleep(0.05)
        time.sleep(1)
        children = live_children(home)
        if len(children) != count or len({c["tty"] for c in children.values()}) != count:
            raise RuntimeError(f"{event}: unexpected PTYs {children}")
        emit(event, children=children, pid=process.pid, **sample(process.pid))
        return children

    try:
        start = measure("baseline", 1)
        (window,) = xdo("search", "--onlyvisible", "--pid", str(process.pid)).splitlines()
        tabs = measure("tabs", 2, "ctrl+shift+t")
        (second,) = tabs.keys() - start.keys()
        split = measure("split", 3, "ctrl+shift+o")
        (third,) = split.keys() - tabs.keys()
        width = tabs[second]["cols"]
        if max(split[second]["cols"], split[third]["cols"]) >= width:
            raise RuntimeError("right split did not narrow the second tab")
        restored = measure("pane_closed", 2, "ctrl+shift+x")
        if restored.keys() != tabs.keys() or restored[second]["cols"] != width:
            raise RuntimeError("pane close did not restore original width")
        remaining = measure("tab_closed", 1, "ctrl+shift+w")
        if remaining.keys() != start.keys():
            raise RuntimeError("tab close did not preserve the first child")
        xdo("windowfocus", "--sync", window, "key", "--clearmodifiers", "ctrl+shift+w")
        status = process.wait(timeout=15)
        hangups = sorted(int(p.stem) for p in home.glob("*.hup"))
        if status or hangups != sorted(split) or live_children(home):
            raise RuntimeError(f"cleanup failed, exit={status}, SIGHUPs={hangups}")
        emit("exit", status=status, hangups=hangups)
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("alpaca", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--trials", type=int, default=3)
    args = parser.parse_args()
    if args.trials < 1 or args.upstream.samefile(args.alpaca):
        parser.error("supply distinct executables and a positive trial count")
    require_xvfb()
    binaries = [("upstream", args.upstream.absolute()), ("alpaca", args.alpaca.absolute())]
    with args.output.open("x") as output:
        for index in range(args.trials):
            for label, binary in (reversed(binaries) if index % 2 else binaries):
                def emit(event, **data):
                    row = dict(event=event, candidate=label, executable=binary.name,
                               trial=index + 1, **data)
                    print(json.dumps(row, sort_keys=True), file=output, flush=True)

                with tempfile.TemporaryDirectory() as home:
                    try:
                        run(binary, Path(home), emit)
                    except Exception as error:
                        emit("error", message=str(error))
                        raise


if __name__ == "__main__":
    if sys.argv[1:] == ["--child"]:
        child()
    else:
        main()
