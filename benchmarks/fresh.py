#!/usr/bin/env python3
"""Repeat the paired workload with a fresh home for every launch, in both orders."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/alpaca"))
from benchmark import TICKS, trial
from smoke import require_xvfb


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("alpaca", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.set_defaults(timeout=60, blocks=128, graphics=False, geometry=None, soak=0)
    args = parser.parse_args()
    require_xvfb()
    if args.upstream.samefile(args.alpaca):
        parser.error("provide two builds")
    builds = [("upstream", args.upstream.absolute()), ("alpaca", args.alpaca.absolute())]
    times = {key: [] for key, _ in builds}
    with args.output.open("x") as out:
        print(json.dumps(dict(event="environment", hz=TICKS, trials=6, fresh_home=True,
                              blocks=args.blocks, graphics=False)), file=out)
        for index in range(6):
            for position, (key, binary) in enumerate(builds, start=1):
                def report(event, **data):
                    if event == "ready":
                        times[key].append(data["startup_ns"] / 1e6)
                    print(json.dumps(dict(event=event, executable=binary.name, candidate=key,
                                          fresh_home=True, trial=index+1, position=position,
                                          **data)), file=out, flush=True)

                with tempfile.TemporaryDirectory() as home:
                    trial(args, binary, Path(home), report)
            builds.reverse()
        for key, binary in builds:
            with binary.open("rb") as stream:
                print(json.dumps(dict(event="binary", candidate=key, executable=binary.name,
                                      sha256=hashlib.file_digest(stream, "sha256").hexdigest())),
                      file=out)
            samples = times[key]
            print(key, "ms", "median", round(median(samples), 2), "range",
                  round(min(samples), 2), round(max(samples), 2))


if __name__ == "__main__":
    main()
