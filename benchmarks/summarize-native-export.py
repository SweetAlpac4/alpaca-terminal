#!/usr/bin/env python3
"""Summarize private GTK export trials using the recorded sample boundary."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
from statistics import median


def distribution(values):
    ordered = sorted(values)
    return dict(n=len(ordered), min=ordered[0], p50=median(ordered),
                p95=ordered[math.ceil(.95 * len(ordered)) - 1], max=ordered[-1])


def summarize(report):
    with report.open() as rows:
        meta = json.loads(next(rows))
        if "cpu_tick_rate" not in meta:
            return None
        ticks = meta["cpu_tick_rate"]
        variants = defaultdict(lambda: defaultdict(list))
        for line in rows:
            row = json.loads(line)
            series = variants[row["variant"]]
            series["input_ms"].append(row["key_ns"] / 1e6)
            series["peak_pss_mib"].append(row["peak_pss_kib"] / 1024)
            before = row["before"]["pss_kib"]
            series["incremental_pss_mib"].append((row["peak_pss_kib"] - before) / 1024)
            series["cpu_ms"].append(row["process_cpu_ticks"] * 1000 / ticks)
            for seconds, sample in row["recovery"].items():
                series[f"retained_pss_mib_{seconds}s"].append((sample["pss_kib"] - before) / 1024)
            if "export_ns" in row:
                series["export_ms"].append(row["export_ns"] / 1e6)
            if "lock_ns" in row:
                series["lock_ms"].append(row["lock_ns"] / 1e6)
            if "load_ns" in row:
                series["pty_mib_per_s"].append(row["load_bytes"] / 2**20 * 1e9 / row["load_ns"])
    return {
        variant: {name: distribution(values) for name, values in series.items()}
        for variant, series in variants.items()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    reports = {}
    for path in sorted(args.directory.glob("*.jsonl")):
        result = summarize(path)
        if result is not None:
            reports[path.stem] = result
    print(json.dumps(reports, indent=2))


if __name__ == "__main__":
    main()
