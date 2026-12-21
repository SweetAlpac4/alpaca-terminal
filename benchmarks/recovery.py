#!/usr/bin/env python3
"""Measure resource recovery over repeated tab creation on a private Xvfb."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

tools = Path(__file__).resolve().parents[1] / "scripts/alpaca"
sys.path.insert(0, str(tools))
from benchmark import FLAGS, isolated_env, sample
from smoke import require_xvfb
from surfaces import live_children, xdo


def run(binary, home, record):
    env = isolated_env(home)
    env.update(XDG_RUNTIME_DIR=str(home), SHELL="/bin/sh")
    command = f"direct:{sys.executable} -B -E -s -S {tools / 'surfaces.py'} --child"
    flags = [*FLAGS, "--shell-integration=none", "--confirm-close-surface=false",
             f"--command={command}"]
    proc = subprocess.Popen([binary, *flags], env=env, cwd=home, stdin=subprocess.DEVNULL)

    def children(count):
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and proc.poll() is None:
            seen = set(live_children(home))
            if len(seen) == count:
                return seen
            time.sleep(.05)
        raise RuntimeError(f"expected {count} PTY children")

    def report(event, cycle=0):
        record(event=event, cycle=cycle, **sample(proc.pid))

    try:
        first = children(1)
        time.sleep(2)
        window, = xdo("search", "--onlyvisible", "--pid", str(proc.pid)).splitlines()
        report("start")
        for cycle in range(1, 11):
            xdo("windowfocus", "--sync", window, "key", "--clearmodifiers", "ctrl+shift+t")
            new, = children(2) - first
            time.sleep(1)
            report("open", cycle)
            xdo("key", "--clearmodifiers", "ctrl+shift+w")
            if children(1) != first or not (home / f"{new}.hup").exists():
                raise RuntimeError("wrong process after close")
            time.sleep(1)
            report("closed", cycle)
        for delay in (4, 10, 15):
            time.sleep(delay)
            report("recovery", cycle)
        xdo("key", "--clearmodifiers", "ctrl+shift+w")
        code = proc.wait(timeout=15)
        hangups = len(list(home.glob("*.hup")))
        if code or hangups != 11 or live_children(home):
            raise RuntimeError("incomplete child cleanup")
        record(event="exit", status=code, hangups=hangups)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("alpaca", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require_xvfb()
    candidates = [args.upstream.absolute(), args.alpaca.absolute()]
    if candidates[0].samefile(candidates[1]):
        parser.error("supply different executables")
    with args.output.open("x") as out:
        for trial in (1, 2):
            for binary in candidates:
                def emit(**data):
                    print(json.dumps(dict(executable=binary.name, trial=trial, **data)),
                          file=out, flush=True)

                with tempfile.TemporaryDirectory() as tmp:
                    run(binary, Path(tmp), emit)
                with binary.open("rb") as stream:
                    emit(event="binary", sha256=hashlib.file_digest(stream, "sha256").hexdigest())
            candidates.reverse()
