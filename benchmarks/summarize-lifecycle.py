#!/usr/bin/env python3
"""Summarize complete isolated lifecycle trials using medians and ranges."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import median


def interval(values, divisor=1):
    middle, low, high = (f"{value / divisor:.2f}" for value in
                         (median(values), min(values), max(values)))
    return f"{middle} [{low}, {high}]"


def lifecycle(rows):
    runs = defaultdict(list)
    for row in rows:
        if "workload" in row:
            runs[row["workload"], row["pair"], row["label"]].append(row)
    if not runs:
        raise ValueError("no lifecycle trials")
    print("Memory in MiB. Lifecycle deltas use the initial sample in the same process.")
    for workload in dict.fromkeys(key[0] for key in runs):
        data = defaultdict(list)
        pairs = {pair for name, pair, _ in runs if name == workload}
        for pair in sorted(pairs):
            for label in ("reference", "candidate"):
                trial = runs[workload, pair, label]
                if not trial or trial[-1]["event"] != "exit":
                    raise ValueError(f"incomplete trial: {workload}, {pair}, {label}")
                initial, = [r for r in trial if r["event"] == "initial"]
                data[label, "initial", "pss_kib"].append(initial["pss_kib"])
                for row in trial:
                    phase = (row["event"], row.get("cycle"))
                    if row["event"] == "recovery":
                        phase = (f"{row['delay_s']} s", row["cycle"])
                    elif row["event"] == "closed" and row["cycle"] not in (1, 10, 25, 50):
                        continue
                    elif row["event"] not in ("open", "closed"):
                        continue
                    for metric in ("pss_kib", "uss_kib", "anon_pss_kib", "rss_kib", "fds", "threads"):
                        data[label, str(phase), metric].append(row[metric] - initial[metric])
        print(f"{workload} ({len(pairs)} pairs)")
        for phase, metric in dict.fromkeys((phase, metric) for _, phase, metric in data):
            ref, app = (data[label, phase, metric] for label in ("reference", "candidate"))
            if len(ref) != len(pairs) or len(app) != len(pairs):
                raise ValueError(f"incomplete samples: {workload}, {phase}, {metric}")
            print(phase, metric, interval(ref, 1024 if metric.endswith("_kib") else 1),
                  interval(app, 1024 if metric.endswith("_kib") else 1))


def cursor(rows):
    groups = defaultdict(list)
    for row in rows:
        if row["event"] != "phase":
            continue
        start, end = row["start"], row["end"]
        per_thread = defaultdict(int)
        for tid in set(start["tasks"]) & set(end["tasks"]):
            before, after = start["tasks"][tid], end["tasks"][tid]
            per_thread[before["name"]] += after["dispatches"] - before["dispatches"]
        groups[row["label"], row["phase"]].append((
            end["cpu_ticks"] - start["cpu_ticks"], per_thread["renderer"], per_thread["io"],
        ))
    required = {"steady", "blinking", "hidden", "restored", "steady_again"}
    phases = {phase for _, phase in groups}
    if (not required.issubset(phases) or
            any(len(groups[label, phase]) != 2
                for label in ("reference", "candidate") for phase in phases)):
        raise ValueError("incomplete cursor phases")
    print("Build Phase CPU_ticks Renderer_dispatches IO_dispatches")
    for (label, phase), samples in groups.items():
        print(label, phase, *(interval(metric) for metric in zip(*samples)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.report.read_text().splitlines()]
    if not rows:
        parser.error("empty report")
    if any(row["event"] == "phase" for row in rows):
        cursor(rows)
    else:
        lifecycle(rows)
