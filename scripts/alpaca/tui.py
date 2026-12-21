#!/usr/bin/env python3
"""Run optional TUI start/quit probes on a disposable Xvfb session."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from benchmark import isolated_env
from smoke import require_xvfb


def child():
    require_xvfb()
    home = Path.home()
    result = {}
    window = subprocess.check_output(
        ["xdotool", "search", "--onlyvisible", "--pid", str(os.getppid())],
        text=True, timeout=5).strip()
    subprocess.run(["xdotool", "windowfocus", "--sync", window], check=True, timeout=5)
    for name, command in json.loads((home / "commands").read_text()).items():
        proc = subprocess.Popen(command, cwd=home / "demo")
        try:
            time.sleep(2)
            if proc.poll() is not None:
                result[name] = f"early exit {proc.returncode}"
                continue
            subprocess.run(["xdotool", "key", "q"], check=True, timeout=5)
            result[name] = proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            result[name] = "timeout"
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=5)
    (home / "results").write_text(json.dumps(result))


def run(args, home):
    require_xvfb()
    env = isolated_env(home)
    env.update(XDG_RUNTIME_DIR=str(home), PYTHONDONTWRITEBYTECODE="1")
    env.pop("TMUX", None)
    env.pop("TMUX_PANE", None)
    demo = home / "demo"
    demo.mkdir()
    (demo / "hello.txt").write_text("Alpaca Terminal\n")
    commands = {"yazi": [str(args.yazi.absolute())]}
    if args.sonora and args.panel:
        # Import only the panel's code in this temporary home. No user music,
        # credentials, configuration or live media session is used.
        modules = home / ".config/pinfetch"
        modules.mkdir(parents=True)
        for src in args.sonora.glob("sonora*.py"):
            shutil.copyfile(src, modules / src.name)
        commands["sonora_desktop"] = [str(args.panel.absolute()), "--desktop"]
    (home / "commands").write_text(json.dumps(commands))
    subprocess.run([args.binary.absolute(), "--gtk-single-instance=false", "-e",
                    sys.executable, "-B", "-E", "-s", "-S", Path(__file__).resolve(), "--child"],
                   cwd=demo, env=env, timeout=30, check=True)
    if "sonora_desktop" in commands:
        time.sleep(3)  # Panel helper shuts down after the last client leaves.
    results = json.loads((home / "results").read_text())
    print(json.dumps(dict(binary=args.binary.name, quit_status=results)))
    if any(results.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    if sys.argv[1:] == ["--child"]:
        child()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("binary", type=Path)
        parser.add_argument("--yazi", type=Path, required=True)
        parser.add_argument("--panel", type=Path, help="trusted spotify-panel executable")
        parser.add_argument("--sonora", type=Path, help="trusted directory with sonora*.py")
        with tempfile.TemporaryDirectory() as tmp:
            run(parser.parse_args(), Path(tmp))
