"""Measure a trusted local archive through registration on alternating fresh homes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from registration import APP, verify


def trial(home, archive, digest, name):
    prefix = home / "app"
    helper = ([prefix / "alpaca-launcher"] if name == "rust" else
              [sys.executable, "-B", prefix / "desktop.py"])
    env = dict(HOME=str(home), XDG_DATA_HOME=str(home / "data"),
               XDG_CONFIG_HOME=str(home / "config"), PATH="/usr/bin:/bin")
    marks = [time.monotonic_ns()]
    with archive.open("rb") as stream:
        verify(hashlib.file_digest(stream, "sha256").hexdigest() == digest, "archive digest")
    marks.append(time.monotonic_ns())
    subprocess.run(["tar", "xzf", archive], cwd=home, env=env, check=True)
    marks.append(time.monotonic_ns())
    subprocess.run(["sha256sum", "--quiet", "-c", "FILES.sha256"], cwd=prefix, env=env, check=True)
    marks.append(time.monotonic_ns())
    # Use blocking waitpid here. Python's timeout polling can round short
    # helper invocations up to the next exponential backoff interval.
    subprocess.run([*helper, "install", prefix], env=env, check=True)
    marks.append(time.monotonic_ns())
    verify((home / ".local/bin/alpaca-terminal").readlink() == prefix / "bin/alpaca-terminal"
           and (home / "data/applications" / f"{APP}.desktop").is_file(), "registration")
    subprocess.run([*helper, "uninstall", prefix], env=env, check=True, timeout=10)
    fields = ("archive_ms", "extract_ms", "files_ms", "register_ms")
    return dict(zip(fields, [(b - a) / 1e6 for a, b in zip(marks, marks[1:])]),
                total_ms=(marks[-1] - marks[0]) / 1e6)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("sha256", help="independently verified digest")
    parser.add_argument("output", type=Path)
    parser.add_argument("--pairs", type=int, default=12)
    args = parser.parse_args()
    verify(args.pairs >= 10 and args.pairs % 2 == 0, "use an even count of at least ten pairs")
    with args.output.open("x") as out:
        for pair in range(args.pairs):
            mem = Path("/proc/meminfo").read_text().split("MemAvailable:")[1].split()[0]
            verify(int(mem) >= 1048576, "available RAM below 1 GiB")
            names = ("python", "rust") if pair % 2 == 0 else ("rust", "python")
            for order, name in enumerate(names, 1):
                with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
                    row = trial(Path(tmp).resolve(), args.archive.resolve(), args.sha256, name)
                    print(json.dumps(dict(pair=pair + 1, order=order, helper=name,
                                          sha256=args.sha256, **row)), file=out, flush=True)


if __name__ == "__main__":
    main()
