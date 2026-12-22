"""Compare launcher transactions on one filesystem in alternating paired trials."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

from registration import APP, ROOT, verify


def memory(pid):
    try:
        values = {}
        for line in Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines():
            name, _, value = line.partition(":")
            if name in ("Pss", "Private_Clean", "Private_Dirty", "Private_Hugetlb"):
                values[name] = int(value.split()[0])
        if "Pss" in values:
            return values["Pss"], sum(value for name, value in values.items() if name != "Pss")
    except OSError:
        pass
    return None


def measure(cmd, env):
    start = time.monotonic_ns()
    process = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL)
    samples = []
    while True:
        pid, status, usage = os.wait4(process.pid, os.WNOHANG)
        if pid:
            elapsed = time.monotonic_ns() - start
            process.returncode = os.waitstatus_to_exitcode(status)
            break
        if (sample := memory(process.pid)) is not None:
            samples.append(sample)
        time.sleep(.00025)
    verify(process.returncode == 0, (cmd[-2:], process.returncode))
    return dict(wall_ms=elapsed / 1e6, cpu_ms=(usage.ru_utime + usage.ru_stime) * 1000,
                pss_kib=max((p for p, _ in samples), default=None),
                uss_kib=max((u for _, u in samples), default=None), samples=len(samples))


def run_trial(helper, home, previous, current):
    env = dict(HOME=str(home), XDG_DATA_HOME=str(home / "data"), PATH="/usr/bin:/bin")
    link = home / ".local/bin/alpaca-terminal"
    desktop = home / "data/applications" / f"{APP}.desktop"
    phases = (
        ("first", (("install", previous),)),
        ("first_remove", (("uninstall", previous),)),
        ("warm", (("install", previous),)),
        ("replacement", (("uninstall", previous), ("install", current))),
        ("rollback", (("uninstall", current), ("install", previous))),
        ("remove", (("uninstall", previous),)),
    )
    for phase, operations in phases:
        result = []
        for action, prefix in operations:
            result.append(measure([*helper, action, prefix], env))
            if action == "install":
                exe = prefix / "bin/alpaca-terminal"
                verify(link.readlink() == exe and f"Exec={exe} " in desktop.read_text(), phase)
            else:
                verify(not os.path.lexists(link) and not os.path.lexists(desktop), phase)
        yield phase, result


def artifact(path):
    data = path.read_bytes()
    return dict(bytes=len(data), gzip_bytes=len(gzip.compress(data, compresslevel=9, mtime=0)),
                sha256=hashlib.sha256(data).hexdigest())


def resources():
    mem = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith(("MemAvailable:", "SwapFree:")):
            name, value, _ = line.split()
            mem[name.rstrip(":") + "_kib"] = int(value)
    return mem | dict(pressure=Path("/proc/pressure/memory").read_text().splitlines(),
                      load=os.getloadavg())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("rust", "previous", "current", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--pairs", type=int, default=12)
    parser.add_argument("--work", type=Path, default=Path(tempfile.gettempdir()))
    args = parser.parse_args()
    verify(args.pairs >= 10, "need at least ten pairs")
    python = ROOT / "scripts/alpaca/desktop.py"
    rust = args.rust.resolve()
    previous, current = args.previous.resolve(), args.current.resolve()
    helpers = [("python", [sys.executable, "-B", python]), ("rust", [rust])]
    with args.output.open("x") as out:
        def emit(**fields):
            print(json.dumps(fields), file=out, flush=True)

        emit(host=platform.platform(), cpus=len(os.sched_getaffinity(0)), python=platform.python_version(),
             python_helper=artifact(python), rust_helper=artifact(rust),
             device=args.work.stat().st_dev, free_bytes=os.statvfs(args.work).f_bavail * os.statvfs(args.work).f_frsize,
             validator=subprocess.check_output(["dpkg-query", "-W", "desktop-file-utils"], text=True).strip(),
             prefixes=[artifact(p / "bin/alpaca-terminal")["sha256"] for p in (previous, current)])
        for pair in range(args.pairs):
            before = resources()
            verify(before["MemAvailable_kib"] >= 1048576, "available RAM dropped below 1 GiB")
            emit(pair=pair + 1, resources=before)
            for order, (name, helper) in enumerate(helpers if pair % 2 == 0 else reversed(helpers), 1):
                with tempfile.TemporaryDirectory(dir=args.work) as directory:
                    for phase, operations in run_trial(helper, Path(directory).resolve(), previous, current):
                        emit(pair=pair + 1, order=order, helper=name, phase=phase, operations=operations)
        emit(resources=resources())


if __name__ == "__main__":
    main()
