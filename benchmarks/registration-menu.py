"""Launch a registered desktop ID through GTK in a private display and bus."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

from registration import APP, ROOT, verify
from native import private as require_headless_sway

sys.path.insert(0, str(ROOT / "scripts/alpaca"))
from benchmark import isolated_env
from smoke import require_xvfb


def poll(check, message):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        result = check()
        if result:
            return result
        time.sleep(.05)
    raise RuntimeError(message)


def invoke(helper, prefix, home):
    env = isolated_env(home)
    env["XDG_DATA_DIRS"] = "/usr/local/share:/usr/share"
    config = Path(env["XDG_CONFIG_HOME"]) / "alpaca-terminal"
    config.mkdir()
    marker = home / "ready"
    release = home / "release"
    probe = home / "probe.sh"
    probe.write_text("#!/bin/sh\nprintf '%s %s\\n' \"$$\" \"$GHOSTTY_RESOURCES_DIR\" > ready.tmp\n"
                     "mv ready.tmp ready\nfor i in $(seq 1 200); do\n"
                     "    test ! -e release || exit 0\n    sleep .05\ndone\nexit 1\n")
    probe.chmod(0o700)
    (config / "config.ghostty").write_text(f"command = direct:/bin/sh {probe}\nlinux-cgroup = never\n")
    subprocess.run([*helper, "install", prefix], env=env, cwd=home, check=True, timeout=10)
    try:
        subprocess.run(["gtk-launch", APP], env=env, cwd=home, check=True, timeout=10)
        poll(marker.is_file, "menu launch did not reach the PTY")
        pid, resources = marker.read_text().split()
        verify(Path(resources) == prefix / "share/ghostty", "wrong prefix")
        owner = subprocess.check_output(
            ["gdbus", "call", "--session", "--dest", "org.freedesktop.DBus",
             "--object-path", "/org/freedesktop/DBus",
             "--method", "org.freedesktop.DBus.GetConnectionUnixProcessID", APP], env=env, text=True)
        app_pid = re.fullmatch(r"\(uint32 (\d+),\)\s*", owner)[1]
        verify(Path(f"/proc/{app_pid}/exe").resolve() == prefix / "bin/alpaca-terminal", "wrong bus owner")
        release.touch()
        poll(lambda: not Path(f"/proc/{pid}").exists(), "PTY child survived")
        poll(lambda: not Path(f"/proc/{app_pid}").exists(), "app process survived")
        print(json.dumps(dict(helper=Path(helper[-1]).name, id=APP, backend=env["GDK_BACKEND"],
                              launch="passed", child_exit="passed")))
    finally:
        release.touch(exist_ok=True)
        subprocess.run([*helper, "uninstall", prefix], env=env, cwd=home, check=True, timeout=10)
        desktop = Path(env["XDG_DATA_HOME"]) / "applications" / f"{APP}.desktop"
        verify(not desktop.exists() and not os.path.lexists(home / ".local/bin/alpaca-terminal"),
               "registration remains")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rust", type=Path)
    parser.add_argument("prefix", type=Path)
    args = parser.parse_args()
    if "TEST_SWAY_PID" in os.environ:
        require_headless_sway()
    else:
        require_xvfb()
    for helper in ([sys.executable, "-B", ROOT / "scripts/alpaca/desktop.py"], [args.rust.resolve()]):
        with tempfile.TemporaryDirectory() as directory:
            invoke(helper, args.prefix.resolve(), Path(directory))
