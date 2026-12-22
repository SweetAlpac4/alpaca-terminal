#!/usr/bin/env python3
"""Record Linux runner capacity and optional build-stage resource usage."""
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time

CGROUP = Path("/sys/fs/cgroup")
CGROUP_FIELDS = ("memory.max", "memory.current", "memory.peak", "memory.events",
                 "memory.swap.max", "memory.swap.current", "cpu.max")


def cgroups():
    for entry in Path("/proc/self/cgroup").read_text().splitlines():
        if entry.startswith("0::"):
            leaf = CGROUP / entry[3:].lstrip("/")
            return {
                str(group.relative_to(CGROUP)) or ".": {
                    field: (group / field).read_text().strip()
                    for field in CGROUP_FIELDS if (group / field).is_file()
                }
                for group in (leaf, *leaf.parents) if group.is_relative_to(CGROUP)
            }
    return {}


def snapshot():
    keys = {"MemTotal", "MemAvailable", "SwapTotal", "SwapFree"}
    memory = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        name, data = line.split(":", 1)
        if name in keys:
            memory[name] = int(data.split()[0])
    return dict(meminfo_kib=memory, affinity_cpus=len(os.sched_getaffinity(0)),
                disk_free_kib=shutil.disk_usage(".").free // 1024,
                cgroup_v2=cgroups())


def main(argv):
    if not argv:
        print(json.dumps(snapshot()))
        return 0
    if len(argv) < 3 or argv[1] != "--":
        raise SystemExit("usage: ci-resources.py [STAGE -- COMMAND [ARG ...]]")
    stage, _, *command = argv
    print(json.dumps(dict(stage=stage, phase="start", **snapshot())), flush=True)
    start = time.monotonic()
    proc = subprocess.run(command, check=False)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    print(json.dumps(dict(stage=stage, phase="end", status=proc.returncode,
                          elapsed_seconds=time.monotonic() - start,
                          user_seconds=usage.ru_utime, system_seconds=usage.ru_stime,
                          max_child_rss_kib=usage.ru_maxrss, **snapshot())), flush=True)
    return proc.returncode if proc.returncode >= 0 else 128 - proc.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
