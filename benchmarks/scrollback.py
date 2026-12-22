"""Measure synthetic history formatting with a verified offline VT harness."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import select
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/alpaca"))
from benchmark import memory_kib


def sample(pid):
    try:
        mem = memory_kib(Path(f"/proc/{pid}/smaps_rollup"))
        return mem["Pss"], mem["Private_Clean"] + mem["Private_Dirty"] + mem.get("Private_Hugetlb", 0)
    except (OSError, KeyError):
        return None


def trial(binary, mode, emit, compressed):
    command = [binary, "--scrollback-benchmark", mode, emit]
    if compressed:
        command.append("compressed")
    with subprocess.Popen(command,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        if not select.select([process.stdout], [], [], 15)[0] or process.stdout.readline() != b"ready\n":
            process.kill()
            raise RuntimeError("benchmark did not reach a parsed history")
        before = sample(process.pid)
        if before is None:
            process.kill()
            raise RuntimeError("missed pre-export memory sample")
        start = time.monotonic()
        process.stdin.write(b"start\n")
        process.stdin.close()
        samples = []
        while True:
            pid, status, usage = os.wait4(process.pid, os.WNOHANG)
            if pid:
                process.returncode = os.waitstatus_to_exitcode(status)
                break
            if time.monotonic() - start > 15:
                process.kill()
                raise RuntimeError("export timed out")
            if (mem := sample(process.pid)) is not None:
                samples.append(mem)
            time.sleep(.0005)
        if process.returncode or not samples:
            raise RuntimeError((mode, process.returncode, len(samples)))
        result = json.loads(process.stdout.read())
    return result | dict(
        before_pss_kib=before[0], before_uss_kib=before[1],
        peak_pss_kib=max(p for p, _ in samples), peak_uss_kib=max(u for _, u in samples),
        samples=len(samples), total_process_cpu_ms=(usage.ru_utime + usage.ru_stime) * 1000,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("sdk", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--format", choices=("plain", "vt", "html"), default="vt")
    parser.add_argument("--pairs", type=int, default=12)
    parser.add_argument("--compressed", action="store_true")
    args = parser.parse_args()
    if args.pairs < 10:
        parser.error("need at least ten pairs")
    library = args.sdk / "lib/libghostty-vt.so"
    with args.output.open("x") as out:
        def log(**values):
            print(json.dumps(values), file=out, flush=True)

        log(kernel=platform.release(), cpus=len(os.sched_getaffinity(0)), format=args.format,
            compressed=args.compressed,
            binary_sha256=hashlib.sha256(args.binary.read_bytes()).hexdigest(),
            sdk_sha256=hashlib.sha256(library.read_bytes()).hexdigest())
        length = None
        for pair in range(args.pairs):
            mem = memory_kib(Path("/proc/meminfo"))
            if mem["MemAvailable"] < 1048576:
                raise RuntimeError("available RAM dropped below 1 GiB")
            modes = ("allocated", "stream")
            for order, mode in enumerate(modes if pair % 2 == 0 else reversed(modes), 1):
                run = trial(args.binary.resolve(), mode, args.format, args.compressed)
                if length is None:
                    length = run["bytes"]
                if length == 0 or length != run["bytes"]:
                    raise RuntimeError("output lengths differ")
                log(pair=pair + 1, order=order, available_kib=mem["MemAvailable"],
                    swap_free_kib=mem["SwapFree"], load=os.getloadavg(), **run)


if __name__ == "__main__":
    main()
