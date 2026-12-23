#!/usr/bin/env python3
"""Observe real cursor pixels and renderer dispatches on private Intel Sway."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

import native
from benchmark import TICKS
from lifecycle import counters, guard

PHASES = (
    ("steady", b"\033[?25h\033[2 q", {True}),
    ("blinking", b"\033[1 q", {False, True}),
    ("hidden", b"\033[?25l", {False}),
    ("restored", b"\033[?25h", {False, True}),
    ("steady_again", b"\033[2 q", {True}),
)


def run(binary, home, seconds, emit, check_visibility):
    fifo = home / "fifo"
    os.mkfifo(fifo)
    with fifo.open("r+b", buffering=0) as control:
        proc = subprocess.Popen([
            binary, *native.FLAGS, "--shell-integration=none",
            "--background=000000", "--cursor-color=ff00ff",
            "-e", "/bin/sh", "-c", "touch ready; exec cat fifo",
        ], env=native.isolated_env(home), cwd=home, stdin=subprocess.DEVNULL)
        try:
            native.wait_for(proc, (home / "ready").exists)

            def observe(phase, expected):
                time.sleep(.8)
                colors = set()
                deadline = time.monotonic() + 1.7
                while time.monotonic() < deadline:
                    rgb = native.frame()
                    colors.add(b"\xff\x00\xff" * 3 in rgb)
                    time.sleep(.08)
                native.check(colors == expected, f"{phase}: cursor observations {colors}")
                guard()
                start = counters(proc.pid, False)
                deadline = time.monotonic() + seconds
                while (left := deadline - time.monotonic()) > 0:
                    time.sleep(min(1, left))
                    guard()
                end = counters(proc.pid, False)
                emit("phase", phase=phase, cursor_visible=sorted(colors), start=start, end=end)

            for phase, sequence, expected in PHASES:
                control.write(sequence)
                observe(phase, expected)
                if check_visibility and phase == "restored":
                    workspaces = json.loads(native.run("swaymsg", "-r", "-t", "get_workspaces"))
                    current, = [workspace["num"] for workspace in workspaces if workspace["focused"]]
                    native.check(current >= 0, "expected a numbered private workspace")
                    next_workspace = max(workspace["num"] for workspace in workspaces) + 1
                    native.run("swaymsg", "workspace", "number", str(next_workspace))
                    observe("occluded", {False})
                    native.run("swaymsg", "workspace", "number", str(current))
                    observe("visible_again", {False, True})
            control.close()
            status = proc.wait(timeout=8)
            native.check(status == 0, f"terminal exited with status {status}")
            emit("exit", status=status)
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
    parser.add_argument("--seconds", type=int, default=12)
    parser.add_argument("--check-visibility", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.seconds < 1:
        parser.error("use a positive idle interval")
    native.private()
    candidates = list(zip(("reference", "candidate"), map(Path.resolve, args.binaries)))
    with args.output.open("x") as log:
        for pair, order in enumerate((candidates, reversed(candidates)), 1):
            for label, binary in order:
                def emit(event, **fields):
                    row = dict(event=event, label=label, pair=pair, **fields)
                    print(json.dumps(row, sort_keys=True, separators=(",", ":")), file=log, flush=True)

                with binary.open("rb") as stream:
                    emit("binary", sha256=hashlib.file_digest(stream, "sha256").hexdigest(),
                         ticks_per_second=TICKS, backend=os.environ["GDK_BACKEND"])
                with tempfile.TemporaryDirectory() as home:
                    run(binary, Path(home), args.seconds, emit, args.check_visibility)


if __name__ == "__main__":
    main()
