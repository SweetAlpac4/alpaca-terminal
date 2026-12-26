#!/usr/bin/env python3
"""Summarize private GTK export trials using the recorded sample boundary."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
from random import Random
from statistics import median


def distribution(values):
    ordered = sorted(values)
    return dict(n=len(ordered), min=ordered[0], p50=median(ordered),
                p95=ordered[math.ceil(.95 * len(ordered)) - 1], max=ordered[-1])


def paired_input(pairs):
    rng = Random(388421)
    deltas = [candidate - baseline for baseline, candidate in pairs]
    p95_deltas = []
    medians = []
    for _ in range(10_000):
        resample = rng.choices(pairs, k=len(pairs))
        before, after = zip(*resample)
        p95_deltas.append(distribution(after)["p95"] - distribution(before)["p95"])
        medians.append(median(b - a for a, b in resample))
    return {
        "candidate_minus_baseline_ms": distribution(deltas),
        "paired_median_interval_ms": [sorted(medians)[249], sorted(medians)[9749]],
        "p95_difference_interval_ms": [sorted(p95_deltas)[249], sorted(p95_deltas)[9749]],
    }


def summarize(report, input_uncertainty=False):
    with report.open() as rows:
        meta = json.loads(next(rows))
        if "cpu_tick_rate" not in meta or meta.get("case", {}).get("queue_close"):
            return None
        ticks = meta["cpu_tick_rate"]
        variants = defaultdict(lambda: defaultdict(list))
        pairs = defaultdict(dict)
        for line in rows:
            row = json.loads(line)
            series = variants[row["variant"]]
            series["input_ms"].append(row["key_ns"] / 1e6)
            if input_uncertainty and meta.get("case", {}).get("repeat") == 1:
                pairs[row["pair"]][row["variant"]] = row["key_ns"] / 1e6
            series["peak_pss_mib"].append(row["peak_pss_kib"] / 1024)
            before = row["before"]["pss_kib"]
            series["incremental_pss_mib"].append((row["peak_pss_kib"] - before) / 1024)
            series["cpu_ms"].append(row["process_cpu_ticks"] * 1000 / ticks)
            for seconds, sample in row["recovery"].items():
                series[f"retained_pss_mib_{seconds}s"].append((sample["pss_kib"] - before) / 1024)
            if "main_cpu_ns" in row:
                series["main_cpu_ms"].append(row["main_cpu_ns"] / 1e6)
            if "export_ns" in row:
                # Signed difference of PTY event timestamps in the same trial.
                series["key_minus_path_ms"].append((row["key_ns"] - row["export_ns"]) / 1e6)
                series["export_ms"].append(row["export_ns"] / 1e6)
            if "lock_ns" in row:
                series["lock_ms"].append(row["lock_ns"] / 1e6)
            if "load_ns" in row:
                series["pty_mib_per_s"].append(row["load_bytes"] / 2**20 * 1e9 / row["load_ns"])
    result = {
        variant: {name: distribution(values) for name, values in series.items()}
        for variant, series in variants.items()
    }
    if pairs and all(set(value) == {"baseline", "candidate"} for value in pairs.values()):
        result["paired_input"] = paired_input([(p["baseline"], p["candidate"]) for p in pairs.values()])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--input-uncertainty", action="store_true",
                        help="bootstrap complete input pairs in single-export trials")
    args = parser.parse_args()
    reports = {}
    for path in sorted(args.directory.glob("*.jsonl")):
        result = summarize(path, args.input_uncertainty)
        if result is not None:
            reports[path.stem] = result
    print(json.dumps(reports, indent=2))


if __name__ == "__main__":
    main()
