"""Verify the key encoder fixtures through the shipped GTK and PTY path."""
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import time
import tty

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/alpaca"))
from benchmark import isolated_env
from input import xdo
from smoke import check_reply, require_xvfb


def client():
    require_xvfb()
    tty.setraw(0)
    (window,) = xdo("search", "--sync", "--onlyvisible", "--pid", str(os.getppid())).splitlines()
    xdo("windowfocus", "--sync", window)
    if int(xdo("getwindowfocus", "getwindowpid")) != os.getppid():
        raise RuntimeError("test client did not obtain Xvfb focus")
    fixtures = [
        ("legacy-up", b"\x1b[?1l", "Up", b"\x1b[A"),
        ("application-up", b"\x1b[?1h", "Up", b"\x1bOA"),
        ("legacy-up-restored", b"\x1b[?1l", "Up", b"\x1b[A"),
        ("control-c", b"", "ctrl+c", b"\x03"),
        ("kitty-press-release", b"\x1b[>11u", "a", b"\x1b[97u\x1b[97;1:3u"),
        ("kitty-pop", b"\x1b[<u", "a", b"a"),
    ]
    result = {}
    for name, mode, key, expected in fixtures:
        check_reply(mode + b"\x1b[H\x1b[6n", b"\x1b[1;1R")
        xdo("key", key)
        seen = b""
        deadline = time.monotonic() + 5
        while len(seen) < len(expected):
            if not select.select([0], [], [], max(0, deadline - time.monotonic()))[0]:
                raise RuntimeError(f"{name} timed out")
            seen += os.read(0, 64)
        if seen != expected or select.select([0], [], [], .05)[0]:
            raise RuntimeError(f"{name} unexpected bytes: {seen.hex()}")
        result[name] = seen.hex()
    return result


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        try:
            result = client()
        except Exception as error:
            result = dict(error=repr(error))
        Path(sys.argv[2]).write_text(json.dumps(result))
    else:
        require_xvfb()
        binary = Path(sys.argv[1]).resolve(strict=True)
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            env = isolated_env(home)
            env["XDG_RUNTIME_DIR"] = str(home)
            subprocess.run([binary, "--gtk-single-instance=false", "--linux-cgroup=never",
                            "--shell-integration=none", "-e", sys.executable, "-I",
                            Path(__file__).resolve(), "--child", home / "keys.json"],
                           env=env, cwd=home, check=True, timeout=30)
            result = json.loads((home / "keys.json").read_text())
            if "error" in result:
                raise RuntimeError(result["error"])
            print(json.dumps(dict(binary=binary.name, **result)))
