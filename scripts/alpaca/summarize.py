#!/usr/bin/env python3
"""Summarize the paired and surface JSONL probes. Preserve raw data separately."""
import json
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])
labels = ("upstream", "alpaca")


def read(name):
    rows = [json.loads(line) for line in (root / name).read_text().splitlines()]
    if any(row["event"] == "error" for row in rows):
        raise ValueError(f"failed probe in {name}")
    trials = rows[0].get("trials") or max(row["trial"] for row in rows)
    for label in labels:
        exits = [r["trial"] for r in rows if r.get("candidate") == label and
                 r["event"] == "exit" and r["status"] == 0]
        if exits != list(range(1, trials + 1)):
            raise ValueError(f"incomplete trials in {name}")
    return rows


def compare(rows, event, key, divisor=1, fresh=None):
    values = []
    for label in labels:
        samples = [row[key] / divisor for row in rows if row["event"] == event and
                   row["candidate"] == label and (fresh is None or row["fresh_home"] == fresh)]
        values.append(f"{median(samples):.2f} [{min(samples):.2f}, {max(samples):.2f}]")
    print(event, key, *values, sep=" | ")


paired = read("paired.jsonl")
for cold in (True, False):
    compare(paired, "ready", "startup_ns", 1e6, cold)
for phase in ("idle", "output", "settled", "presented"):
    for metric in ("pss_kib", "uss_kib", "rss_kib", "threads", "fds", "cpu_percent_one_core"):
        compare(paired, phase, metric, 1024 if metric.endswith("_kib") else 1)
compare(paired, "output", "mib_per_second")
if paired[0]["graphics"]:
    compare(paired, "graphics", "parser_ns", 1e6)
surfaces = read("surfaces.jsonl")
for phase in ("baseline", "tabs", "split", "pane_closed", "tab_closed"):
    for metric in ("pss_kib", "threads", "fds"):
        compare(surfaces, phase, metric, 1024 if metric == "pss_kib" else 1)
