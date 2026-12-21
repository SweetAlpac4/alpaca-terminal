#!/usr/bin/env python3
"""Check tig and visible Pinfetch PNG output on a private Xvfb display."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/alpaca"))
from benchmark import isolated_env
from smoke import pixels, require_xvfb


def run_child():
    require_xvfb()
    home = Path.home()
    report = {}
    try:
        window, = subprocess.check_output(
            ["xdotool", "search", "--onlyvisible", "--pid", str(os.getppid())],
            text=True, timeout=5).splitlines()
        subprocess.run(["xdotool", "windowfocus", "--sync", window], check=True, timeout=5)
        subprocess.run(["git", "init", "-q", "-b", "main"], check=True, timeout=5)
        Path("sample").write_text("Alpaca\n")
        subprocess.run(["git", "add", "sample"], check=True, timeout=5)
        tig = subprocess.Popen(["tig", "status"])
        try:
            time.sleep(1)
            if tig.poll() is not None:
                raise RuntimeError("early exit from tig")
            subprocess.run(["xdotool", "key", "q"], check=True, timeout=5)
            report["tig_status"] = tig.wait(timeout=5)
        finally:
            if tig.poll() is None:
                tig.terminate()
                tig.wait(timeout=5)
        print("\x1b[2J\x1b[H", end="", flush=True)
        report["preview_status"] = subprocess.run(["pinfetch", "preview"], timeout=10).returncode
        report["png_spans"] = pixels(True)
    except Exception as exc:
        report["error"] = repr(exc)
    (home / "report").write_text(json.dumps(report))


def run(binary):
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        env = isolated_env(home)
        env.update(XDG_RUNTIME_DIR=tmp, PYTHONDONTWRITEBYTECODE="1")
        for key in ("TMUX", "TMUX_PANE", "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                    "GIT_CONFIG_GLOBAL", "TIGRC_USER", "ZDOTDIR", "KITTY_LISTEN_ON"):
            env.pop(key, None)
        config = Path(env["XDG_CONFIG_HOME"]) / "pinfetch"
        config.mkdir()
        png = config / "bars.png"
        pattern = (b"\xff\0\0" * 120 + b"\0\xff\0" * 120) * 120
        subprocess.run(["magick", "-size", "240x120", "-depth", "8", "rgb:-", png],
                       input=pattern, check=True, env=env, timeout=5)
        (config / "config").write_text(f"image = {png}\nimage_size = 24x6\ncontent = none\n")
        demo = home / "demo"
        demo.mkdir()
        subprocess.run([binary.absolute(), "--gtk-single-instance=false", "-e", sys.executable,
                        "-B", "-E", "-s", "-S", Path(__file__).resolve(), "--probe"],
                       cwd=demo, env=env, check=True, timeout=40)
        result = json.loads((home / "report").read_text())
        print(json.dumps(dict(binary=binary.name, **result)))
        if result.get("error") or result["tig_status"] or result["preview_status"]:
            raise SystemExit(1)


if __name__ == "__main__":
    require_xvfb()
    if sys.argv[1:] == ["--probe"]:
        run_child()
    else:
        run(Path(sys.argv[1]))
