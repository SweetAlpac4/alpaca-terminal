#!/usr/bin/env python3
"""Compare one-surface churn and timed recovery on private Intel Sway."""
import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

import native
from benchmark import FLAGS, TICKS, isolated_env, memory_kib
import surfaces

MAPPING = re.compile(r"^([0-9a-f]+)-([0-9a-f]+) (\S+) \S+ \S+ \d+\s*(.*)$")
RECOVERY = (1, 10, 30, 60, 120)
CHECKPOINTS = (1, 10, 25, 50, 100)
PACKAGE_TEMP = next((p.with_name("temp") for p in sorted(
    Path("/sys/class/thermal").glob("thermal_zone*/type"))
    if p.read_text().strip() == "x86_pkg_temp"), None)


def mappings(proc):
    """Aggregate mappings without saving ASLR addresses or host paths."""
    totals = defaultdict(lambda: dict(count=0, size=0, rss=0, pss=0, private=0))
    areas = []
    for line in (proc / "smaps").read_text().splitlines():
        match = MAPPING.match(line)
        if match:
            start, end, perms, path = match.groups()
            areas.append((int(start, 16), int(end, 16), perms, path, defaultdict(int)))
        elif areas:
            key = line.partition(":")[0]
            if key in ("Size", "Rss", "Pss", "Private_Clean", "Private_Dirty"):
                field = "private" if key.startswith("Private_") else key.lower()
                areas[-1][-1][field] += int(line.split()[1])

    for index, (start, end, perms, path, values) in enumerate(areas):
        name = path or f"anonymous {perms}"
        if name.startswith("/") and not name.startswith("/dev/"):
            name = Path(name).name
        # glibc on this x86-64 host reserves aligned 64 MiB address
        # ranges for secondary malloc heaps. This is a layout heuristic.
        if not path and perms == "rw-p" and start % (64 << 20) == 0 and index + 1 < len(areas):
            lo, hi, guard_perms, guard_path, _ = areas[index + 1]
            if lo == end and hi - start == 64 << 20 and guard_perms == "---p" and not guard_path:
                name = "anonymous rw-p (64 MiB heap layout)"
        item = totals[name]
        item["count"] += 1
        for field, value in values.items():
            item[field] += value
    return totals


def counters(pid, detailed):
    data = native.resources(pid)
    proc = Path("/proc", str(pid))
    info = memory_kib(proc / "smaps_rollup")
    data.update(swap_kib=info["Swap"], file_pss_kib=info["Pss_File"],
                shmem_pss_kib=info["Pss_Shmem"])
    tasks = {}
    for task in (proc / "task").iterdir():
        try:
            name = (task / "comm").read_text().strip()
            runtime, _, dispatches = map(int, (task / "schedstat").read_text().split())
        except FileNotFoundError:
            continue
        tasks[task.name] = dict(name=name, cpu_ns=runtime, dispatches=dispatches)
    data["tasks"] = tasks
    data["pressure"] = {name: Path("/proc/pressure", name).read_text().splitlines()
                        for name in ("memory", "io", "cpu")}
    if PACKAGE_TEMP is not None:
        data["package_celsius"] = int(PACKAGE_TEMP.read_text()) / 1000
    if detailed:
        data["mappings_kib"] = mappings(proc)
    return data


def guard():
    mem = memory_kib(Path("/proc/meminfo"))
    native.check(mem["MemAvailable"] > 2 * 1024**2, "runtime memory guard")
    native.check(mem["SwapTotal"] == 0 or mem["SwapFree"] >= 256 * 1024, "swap headroom")
    full = Path("/proc/pressure/memory").read_text().splitlines()[1].split()[1]
    native.check(float(full.split("=")[1]) < 2, "sustained memory pressure")
    if PACKAGE_TEMP is not None:
        native.check(int(PACKAGE_TEMP.read_text()) < 90000, "CPU package at 90°C")


def run(binary, workload, cycles, recovery, home, emit, arena_limit=None):
    env = isolated_env(home)
    env.update(SHELL="/bin/sh")
    if arena_limit is not None:
        env["GLIBC_TUNABLES"] = f"glibc.malloc.arena_max={arena_limit}"
    command = f"direct:{sys.executable} -B -E -s -S {surfaces.__file__} --child"
    flags = [*FLAGS, "--shell-integration=none", "--confirm-close-surface=false",
             "--keybind=ctrl+alt+j=close_surface", f"--command={command}"]
    log = (home / "stderr").open("wb")
    started = time.monotonic_ns()
    with log:
        proc = subprocess.Popen([binary, *flags], env=env, cwd=home,
                                stdin=subprocess.DEVNULL, stderr=log)

    def report(event, detailed=False, **fields):
        guard()
        emit(event, **fields, **counters(proc.pid, detailed))

    def press(key):
        if os.environ["GDK_BACKEND"] == "x11":
            display = (Path(os.environ["XDG_RUNTIME_DIR"]) / "displays").read_text().splitlines()[2]
            native.check(display == os.environ["DISPLAY"], "XWayland display mismatch")
            native.wait_for(proc, lambda: int(native.run("xdotool", "getwindowfocus",
                                                         "getwindowpid")) == proc.pid)
            native.run("xdotool", "key", "ctrl+alt+j" if key == "pane" else "ctrl+shift+" + key)
        elif key == "pane":
            native.run("wtype", "-s", "100", "-M", "ctrl", "-M", "alt", "-k", "j", "-s", "80")
        else:
            native.run("wtype", "-s", "100", "-M", "ctrl", "-M", "shift", "-k", key, "-s", "80")

    def children(count):
        def observe():
            seen = surfaces.live_children(home)
            if len(seen) == count and len({c["tty"] for c in seen.values()}) == count:
                return seen
        return native.wait_for(proc, observe)

    try:
        first = children(1)
        first_pid, = first
        emit("ready", startup_ns=time.monotonic_ns() - started, geometry=first[first_pid])
        time.sleep(2)
        report("initial", True)
        seen = set(first)
        for cycle in range(1, cycles + 1):
            guard()
            press({"tab": "t", "split": "o", "window": "n"}[workload])
            opened = children(2)
            new, = opened.keys() - first.keys()
            seen.add(new)
            time.sleep(.45)
            opened = children(2)
            if workload in ("split", "window"):
                native.wait_for(proc, lambda: children(2)[first_pid]["cols"] < first[first_pid]["cols"])
            if cycle in CHECKPOINTS or cycle == cycles:
                report("open", cycle in (1, cycles), cycle=cycle)
            press({"tab": "w", "split": "pane", "window": "w"}[workload])
            native.wait_for(proc, lambda: children(1) == first and (home / f"{new}.hup").exists())
            closed = time.monotonic()
            if cycle != cycles:
                time.sleep(.45)
                report("closed", cycle=cycle)
        for delay in recovery:
            # Poll pressure without interacting with the terminal between samples.
            while (left := closed + delay - time.monotonic()) > 0:
                time.sleep(min(1, left))
                guard()
            report("recovery", delay in (1, recovery[-1]), cycle=cycles, delay_s=delay,
                   elapsed_s=time.monotonic() - closed)
        press("w")
        native.check(proc.wait(timeout=10) == 0 and not surfaces.live_children(home),
                     "terminal or child left after final close")
        hangups = {int(p.stem) for p in home.glob("*.hup")}
        native.check(seen == hangups and len(seen) == cycles + 1, "missing hangups")
        emit("exit", hangups=len(hangups))
    except Exception as error:
        emit("error", message=str(error))
        raise
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        for child in surfaces.live_children(home):
            if Path("/proc", str(child), "cwd").resolve() == home:
                try:
                    os.kill(child, 15)
                except ProcessLookupError:
                    pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binaries", type=Path, nargs=2, metavar="BINARY")
    parser.add_argument("--workloads", nargs="+", choices=("tab", "split", "window"),
                        default=["tab", "split", "window"])
    parser.add_argument("--cycles", type=int, default=50)
    parser.add_argument("--pairs", type=int, default=2)
    parser.add_argument("--recovery", type=int, nargs="+", default=RECOVERY)
    parser.add_argument("--candidate-arena-limit", type=int,
                        help="diagnostic glibc arena limit for the second executable")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not 1 <= args.cycles <= 100 or args.pairs < 1:
        parser.error("use 1–100 cycles and at least one pair")
    if tuple(sorted(set(args.recovery))) != tuple(args.recovery) or args.recovery[0] < 1:
        parser.error("recovery times must be positive and increasing")
    if args.candidate_arena_limit is not None and args.candidate_arena_limit < 1:
        parser.error("the diagnostic arena limit must be positive")
    native.private()
    candidates = list(zip(("reference", "candidate"), map(Path.resolve, args.binaries)))
    with args.output.open("x") as log:
        def write(**row):
            print(json.dumps(row, sort_keys=True, separators=(",", ":")), file=log, flush=True)

        for label, binary in candidates:
            with binary.open("rb") as stream:
                write(event="binary", label=label, binary=binary.name,
                      sha256=hashlib.file_digest(stream, "sha256").hexdigest(),
                      backend=os.environ["GDK_BACKEND"], ticks_per_second=TICKS,
                      kernel=os.uname().release, arena_limit=args.candidate_arena_limit
                      if label == "candidate" else None)
        for pair in range(1, args.pairs + 1):
            for workload in args.workloads:
                order = candidates if pair % 2 else reversed(candidates)
                for label, binary in order:
                    def emit(event, **data):
                        write(event=event, label=label, pair=pair, workload=workload, **data)

                    with tempfile.TemporaryDirectory() as scratch:
                        limit = args.candidate_arena_limit if label == "candidate" else None
                        run(binary, workload, args.cycles, args.recovery, Path(scratch), emit, limit)


if __name__ == "__main__":
    main()
