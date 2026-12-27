#!/usr/bin/env python3
"""Compare rasterized text between two terminals on an isolated Xvfb display."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/alpaca"))
from benchmark import isolated_env
from smoke import require_xvfb

TEXT = ["!= === -> => <= >= //", "\ue0b0  \ue0b2  ", "😀"]
if os.environ.get("TEST_GLYPHS_WITH_ICONS") == "1":
    TEXT[1] += "\uf17c  \uf120  \uf09b"
MARK = "\x1b[48;2;255;0;255m" + " " * 24 + "\x1b[0m"


def sample():
    # Locate the grid by its two magenta bars. This excludes all UI chrome
    # without assuming a particular window manager or a fixed pixel origin.
    require_xvfb()
    frame = subprocess.check_output(
        ["import", "-silent", "-window", "root", "-depth", "8", "ppm:-"], timeout=5)
    header = re.match(rb"P6\s+(\d+)\s+(\d+)\s+255\s", frame)
    if header is None:
        raise RuntimeError("expected 8-bit RGB")
    stride = 3 * int(header[1])
    pixels = frame[header.end():]
    pattern = b"\xff\x00\xff" * 20
    start = pixels.find(pattern)
    end = pixels.rfind(pattern) + len(pattern)
    if start < 0 or start % 3 or end % 3:
        return None
    top, left = divmod(start, stride)
    bottom, right = divmod(end, stride)
    height, rem = divmod(bottom - top + 1, len(TEXT) + 2)
    if rem or height < 8 or (right - left) % (24 * 3):
        return None
    data = []
    for index in range(1, len(TEXT) + 1):
        y = (top + index * height) * stride
        line = b"".join(pixels[i + left:i + right] for i in range(y, y + height * stride, stride))
        colors = list(zip(line[::3], line[1::3], line[2::3]))
        data.append(dict(sha256=hashlib.sha256(line).hexdigest(),
                         ink=sum(max(rgb) > 80 for rgb in colors),
                         color=sum(max(rgb) - min(rgb) > 80 for rgb in colors)))
    if min(d["ink"] for d in data) < 10 or data[-1]["color"] < 10:
        return None
    return dict(cell_px=[(right - left) // 72, height], ligatures=data[0], nerd=data[1], emoji=data[2])


def probe():
    require_xvfb()
    home = Path.home()
    history = [f"line {i:04d}" for i in range(160)]
    print("\x1b[?25l" + "\n".join(history), flush=True)
    time.sleep(.8)
    window, = subprocess.check_output(
        ["xdotool", "search", "--onlyvisible", "--pid", str(os.getppid())],
        text=True, timeout=5).splitlines()
    subprocess.run(["xdotool", "windowfocus", "--sync", window, "key", "--delay", "100",
                    "ctrl+shift+a", "ctrl+shift+c"], check=True, timeout=5)
    time.sleep(.3)
    copied = subprocess.check_output(["xclip", "-selection", "clipboard", "-o"],
                                     text=True, timeout=5)
    if copied.strip().splitlines() != history:
        raise ValueError("scrollback copy mismatch")
    subprocess.run(["xdotool", "key", "Escape"], check=True, timeout=5)
    time.sleep(.2)
    print("\x1b[2J" + "".join(f"\x1b[{row};3H{value}" for row, value in
                            enumerate([MARK, *TEXT, MARK], 3)), end="", flush=True)
    for _ in range(12):
        time.sleep(.2)
        data = sample()
        if data:
            data["copied_lines"] = len(history)
            (home / "report").write_text(json.dumps(data))
            return
    raise ValueError("glyph sampling failed")


def measure(binary, flags, family, font_files):
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        env = isolated_env(home)
        env["XDG_RUNTIME_DIR"] = tmp
        fonts = Path(env["XDG_DATA_HOME"]) / "fonts"
        fonts.mkdir()
        for face in font_files:
            (fonts / face.name).symlink_to(face)
        config = home / "fonts.conf"
        config.write_text(f"<fontconfig><dir>{fonts}</dir><cachedir>{home / 'cache'}</cachedir></fontconfig>")
        env["FONTCONFIG_FILE"] = str(config)
        env["TEST_GLYPHS_WITH_ICONS"] = "0" if family == "JetBrains Mono" else "1"
        subprocess.run([binary.absolute(), "--gtk-single-instance=false", "--background=#000000",
                        "--foreground=#ffffff", f"--font-family={family}",
                        "--font-size=14", "--keybind=ctrl+shift+a=select_all", *flags,
                        "-e", sys.executable, "-B", "-E", "-s", "-S",
                        Path(__file__).resolve(), "--probe"],
                       cwd=home, env=env, check=True, timeout=20)
        return json.loads((home / "report").read_text())


if __name__ == "__main__":
    require_xvfb()
    if sys.argv[1:] == ["--probe"]:
        probe()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("baseline", type=Path)
        parser.add_argument("candidate", type=Path)
        parser.add_argument("--font-family", default="JetBrains Mono")
        parser.add_argument("--font-file", type=Path, action="append")
        args = parser.parse_args()
        baseline, candidate = args.baseline, args.candidate
        if baseline.samefile(candidate):
            raise ValueError("provide two builds")
        fonts = ([font.resolve(strict=True) for font in args.font_file] if args.font_file else
                 [Path(__file__).resolve().parents[1] / "src/font/res/JetBrainsMonoNoNF-Regular.ttf"])
        results = {}
        for binary in (baseline, candidate):
            normal = measure(binary, [], args.font_family, fonts)
            disabled = measure(binary, ["--font-feature=-calt,-liga,-dlig"], args.font_family, fonts)
            if normal["ligatures"] == disabled["ligatures"]:
                raise ValueError("font features have no visible effect")
            results[binary.name] = dict(default=normal, disabled=disabled)
        print(json.dumps(results, indent=2))
        if results[baseline.name] != results[candidate.name]:
            raise ValueError("different raster or geometry")
