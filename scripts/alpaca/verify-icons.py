#!/usr/bin/env python3
"""Reject missing, extra or stale Alpaca icons before uploading Linux artifacts."""
import argparse
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2] / "images/alpaca"
ICON = "io.github.SweetAlpac4.AlpacaTerminal.png"
RESOURCE = "/io/github/SweetAlpac4/AlpacaTerminal/icons/"
SIZES = (16, 24, 32, 48, 64, 128, 256, 512, 1024)


def verify(prefix):
    binary = prefix / "bin/alpaca-terminal"
    directory = prefix / "share/icons"
    expected = {}
    for size in SIZES:
        for scale, suffix in ((1, ""), (2, "@2")):
            name = f"{size}x{size}{suffix}/apps/{ICON}"
            expected[name] = (ROOT / f"{size * scale}.png").read_bytes()

    installed = {p.relative_to(directory) for p in directory.rglob("*") if not p.is_dir()}
    if installed != {Path("hicolor") / name for name in expected}:
        raise SystemExit("Unexpected hicolor file inventory")
    resources = subprocess.check_output(["gresource", "list", binary], text=True).splitlines()
    embedded = [p for p in resources if p.startswith(RESOURCE) and p.endswith(".png")]
    if sorted(embedded) != sorted(RESOURCE + name for name in expected):
        raise SystemExit("Unexpected embedded icon inventory")

    for name, data in expected.items():
        path = directory / "hicolor" / name
        if path.is_symlink() or path.read_bytes() != data:
            raise SystemExit(f"Installed icon mismatch for {name}")
        if subprocess.check_output(["gresource", "extract", binary, RESOURCE + name]) != data:
            raise SystemExit(f"Embedded icon mismatch for {name}")
    print(f"Verified {len(expected)} installed and {len(embedded)} embedded icons")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", type=Path)
    verify(parser.parse_args().prefix)
