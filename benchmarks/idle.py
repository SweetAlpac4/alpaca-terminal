"""Compare terminal CPU ticks and dispatch counts over longer idle intervals."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

from native import FLAGS, check, isolated_env, private, resources, wait_for


def snapshot(pid):
    dispatches = {}
    for task in Path("/proc", str(pid), "task").iterdir():
        try:
            dispatches[task.name] = int((task / "schedstat").read_text().split()[2])
        except FileNotFoundError:
            continue
    return dict(**resources(pid), dispatches=dispatches)


def measure(binary, home, seconds):
    env = isolated_env(home)
    ready = home / "ready"
    ready.unlink(missing_ok=True)
    proc = subprocess.Popen([binary, *FLAGS, "-e", "/bin/sh", "-c", "touch ready; read line"],
                            cwd=home, env=env, stdin=subprocess.DEVNULL)
    try:
        wait_for(proc, ready.exists)
        time.sleep(3)
        start = snapshot(proc.pid)
        time.sleep(seconds)
        end = snapshot(proc.pid)
        run_key()
        check(proc.wait(timeout=8) == 0, "terminal exit")
        return dict(start=start, end=end)
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=8)


def run_key():
    # This probe requires a private Wayland display.
    private()
    subprocess.run(["wtype", "-s", "150", "-k", "Return", "-s", "100"], timeout=5, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binaries", nargs=2, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--seconds", default=20, type=int)
    args = parser.parse_args()
    private()
    check(os.environ["GDK_BACKEND"] == "wayland", "Wayland only")
    with tempfile.TemporaryDirectory() as tmp, args.output.open("x") as log:
        for index, pair in enumerate((args.binaries, reversed(args.binaries)), 1):
            for binary in pair:
                home = Path(tmp) / binary.name
                home.mkdir(exist_ok=True)
                result = measure(binary.absolute(), home, args.seconds)
                print(json.dumps(dict(binary=binary.name, trial=index, hz=os.sysconf("SC_CLK_TCK"),
                                      **result)), file=log, flush=True)
