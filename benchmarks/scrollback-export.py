#!/usr/bin/env python3
"""Sample one native Zig formatter process at a time on the GTK fixture."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
from selectors import DefaultSelector, EVENT_READ
import stat
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/alpaca"))
from benchmark import memory_kib


def sample(pid):
    fields = memory_kib(Path(f"/proc/{pid}/smaps_rollup"))
    return [fields["Pss"], fields["Private_Clean"] + fields["Private_Dirty"]]


def run(binary, mode, history, emit, rows, load, export):
    command = [binary, mode, history, emit, str(rows), load, export]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            with DefaultSelector() as mux:
                mux.register(proc.stdout, EVENT_READ)
                if not mux.select(15) or proc.stdout.readline() != b"ready\n":
                    raise RuntimeError(f"formatter did not start: {command}")
                before = sample(proc.pid)
                observed = [before]
                proc.stdin.write(b"x")
                proc.stdin.flush()
                deadline = time.monotonic() + 10
                while True:
                    observed.append(sample(proc.pid))
                    if mux.select(0.003):
                        stats = json.loads(proc.stdout.readline())
                        break
                    if time.monotonic() > deadline:
                        raise TimeoutError(f"export timed out: {command}")
                retained = sample(proc.pid)
                observed.append(retained)
                time.sleep(1)
                settled = sample(proc.pid)
                proc.stdin.write(b"x")
                proc.stdin.flush()
            if proc.wait(timeout=5) != 0:
                raise RuntimeError(f"formatter failed: {command}")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()

    with export.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    size = export.stat().st_size
    if stat.S_IMODE(export.stat().st_mode) != 0o600 or size == 0:
        raise RuntimeError("unexpected export permissions or empty fixture")
    export.unlink()
    return dict(stats, mode=mode, history=history, format=emit, rows=rows, load=load,
                available_kib=memory_kib(Path("/proc/meminfo"))["MemAvailable"],
                output_sha256=digest, bytes=size, before_kib=before,
                peak_kib=list(map(max, zip(*observed))), retained_kib=retained,
                settled_kib=settled, samples=len(observed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--pairs", type=int, default=6)
    parser.add_argument("--rows", type=int, nargs="+", default=[90000])
    parser.add_argument("--formats", nargs="+", default=["vt"])
    parser.add_argument("--load", nargs="+", choices=["idle", "active"], default=["idle", "active"])
    args = parser.parse_args()
    if args.pairs < 1:
        parser.error("--pairs must be positive")
    binary = args.binary.resolve(strict=True)
    with binary.open("rb") as file:
        binary_sha = hashlib.file_digest(file, "sha256").hexdigest()
    with tempfile.TemporaryDirectory() as scratch, args.report.open("x") as report:
        export = Path(scratch) / "history"
        for rows, emit, load in itertools.product(args.rows, args.formats, args.load):
            expected = None
            for history in ["resident", "compressed"]:
                for pair in range(args.pairs):
                    order = ["live", "preserved", "staged"]
                    for mode in order if pair % 2 == 0 else reversed(order):
                        if memory_kib(Path("/proc/meminfo"))["MemAvailable"] < 2 * 1024 * 1024:
                            raise RuntimeError("less than 2 GiB available for export trials")
                        row = run(binary, mode, history, emit, rows, load, export)
                        report.write(json.dumps(dict(row, pair=pair + 1, binary_sha256=binary_sha)) + "\n")
                        report.flush()
                        if expected is None:
                            expected = row["output_sha256"]
                        elif row["output_sha256"] != expected:
                            raise RuntimeError(f"output mismatch in {mode}/{history}/{emit}/{rows}/{load}")


if __name__ == "__main__":
    main()
