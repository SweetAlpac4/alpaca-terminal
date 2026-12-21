#!/usr/bin/env python3
"""Report per-run costs for repeated output and tab cleanup, in raw trial order."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import median


def runs(rows, binaries, expected):
    grouped = defaultdict(list)
    for row in rows:
        if row["event"] == "environment":
            continue
        binary = row["executable"]
        if row["event"] == "binary":
            if binaries[binary] != row["sha256"]:
                raise ValueError(f"binary mismatch for {binary}")
            continue
        grouped[binary, row["trial"]].append(row)
    for binary in binaries:
        if {t for b, t in grouped if binary == b} != set(range(1, expected + 1)):
            raise ValueError(f"incomplete trials for {binary}")
    for (binary, trial), values in grouped.items():
        if values[-1]["event"] != "exit" or values[-1]["status"]:
            raise ValueError(f"missing successful exit for {binary} trial {trial}")
        yield binary, trial, values


def history(rows, binaries):
    hz = rows[0]["hz"]
    print("build trial batches MiB median_MiB/s median_cpu_ms first_KiB_above_idle first_MiB last_MiB")
    for binary, trial, values in runs(rows, binaries, rows[0]["trials"]):
        idle, = [v for v in values if v["event"] == "idle"]
        batches = [v for v in values if v["event"] == "output"]
        settled = [v for v in values if v["event"] == "settled"]
        if not batches or [v["batch"] for v in settled] != [v["batch"] for v in batches]:
            raise ValueError("incomplete output samples")
        elapsed = [1000 * (v["cpu_ticks"] - prev["cpu_ticks"]) / hz
                   for v, prev in zip(batches, [idle, *settled[:-1]])]
        print(binary, trial, len(batches), sum(v["bytes_written"] for v in batches) / 2**20,
              round(median(v["mib_per_second"] for v in batches), 2), median(elapsed),
              settled[0]["pss_kib"] - idle["pss_kib"],
              round(settled[0]["pss_kib"] / 1024, 2), round(settled[-1]["pss_kib"] / 1024, 2))


def recovery(rows, binaries):
    print("build trial PSS_MiB_start closed_1_to_10 recovery_5_15_30_s final_threads final_FDs HUPs")
    for binary, trial, values in runs(rows, binaries, 2):
        selected = [v for v in values if v["event"] in ("start", "closed", "recovery")]
        if len(selected) != 14 or values[-1]["hangups"] != 11:
            raise ValueError("incomplete recovery trial")
        print(binary, trial, *(round(v["pss_kib"] / 1024, 2) for v in selected),
              selected[-1]["threads"], selected[-1]["fds"], values[-1]["hangups"])


def read(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    root = parser.parse_args().directory
    paired = read(root / "paired.jsonl")
    digests = {r["executable"]: r["sha256"] for r in paired if r["event"] == "binary"}
    if len(digests) != 2:
        raise ValueError("missing candidate hashes")
    history(paired, digests)
    if (root / "soak.jsonl").exists():
        history(read(root / "soak.jsonl"), digests)
    if (root / "recovery.jsonl").exists():
        recovery(read(root / "recovery.jsonl"), digests)
