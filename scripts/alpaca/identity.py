#!/usr/bin/env python3
"""Verify packaging, config isolation and independent D-Bus names under x11.sh."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from benchmark import isolated_env
from smoke import require_xvfb

APP_ID = "io.github.SweetAlpac4.AlpacaTerminal"
GHOST_ID = "com.mitchellh.ghostty"


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(binary, upstream, home):
    require_xvfb()
    env = isolated_env(home)
    env["XDG_RUNTIME_DIR"] = str(home)
    prefix = binary.parent.parent
    share = prefix / "share"
    desktop = share / "applications" / (APP_ID + ".desktop")
    subprocess.run(["desktop-file-validate", desktop], check=True)
    check("Name=ALpy" in desktop.read_text().splitlines(), "wrong menu name")
    short = prefix / "bin/alpy"
    check(short.samefile(binary), "command alias does not resolve to the same executable")
    versions = [subprocess.check_output([exe, "+version"], cwd=home, env=env)
                for exe in (short, binary)]
    version = (Path(__file__).resolve().parents[2] / "ALPACA_VERSION").read_bytes().strip()
    check(versions[0] == versions[1] and versions[0].splitlines()[0] == b"ALpy " + version,
          "command versions must match the checkout")
    for path in (desktop, share / "dbus-1/services" / (APP_ID + ".service"),
                 share / "systemd/user" / ("app-" + APP_ID + ".service")):
        text = path.read_text()
        check(APP_ID in text and "alpaca-terminal" in text, str(path))
    check(not (prefix / "bin/ghostty").exists(), "executable collision")
    check(not (share / "applications" / (GHOST_ID + ".desktop")).exists(), "desktop collision")
    config = home / "config"
    ghost = config / "ghostty"
    ghost.mkdir()
    sentinel = "font-size = 17\n"
    (ghost / "config.ghostty").write_text(sentinel)
    alpaca = config / "alpaca-terminal"
    alpaca.mkdir()

    def configured_size():
        output = subprocess.check_output([binary, "+show-config"], env=env, cwd=home, text=True)
        return next((float(line.split("=")[1]) for line in output.splitlines()
                     if line.startswith("font-size = ")), None)

    (alpaca / "config").write_text("font-size = 14\n")
    check(configured_size() == 14, "legacy configuration ignored")
    (alpaca / "config.ghostty").write_text("font-size = 15\nbackground-opacity = 0.9\n")
    check(configured_size() == 15, "config.ghostty priority")
    check((ghost / "config.ghostty").read_text() == sentinel, "Ghostty config changed")
    processes = []
    try:
        for exe, bus in ([(upstream, GHOST_ID)] if upstream else []) + [(binary, APP_ID)]:
            marker = home / bus
            child_env = env.copy()
            if exe == binary:
                child_env["GHOSTTY_RESOURCES_DIR"] = str(home / "other-terminal")
            # -e forces non-unique instances, which would invalidate this test.
            probe = home / "marker.py"
            probe.write_text("import os,sys,time\n"
                             "with open(sys.argv[1], 'w') as f:\n"
                             "    f.write(os.environ['GHOSTTY_RESOURCES_DIR'])\n"
                             "time.sleep(20)\n")
            proc = subprocess.Popen([exe, "--gtk-single-instance=true", "--linux-cgroup=never",
                                     f"--command=direct:{sys.executable} -I {probe} {marker}"],
                                    env=child_env, cwd=home)
            processes.append(proc)
            deadline = time.monotonic() + 12
            while not marker.is_file() or marker.stat().st_size == 0:
                if proc.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError(f"{bus} failed to launch")
                time.sleep(.05)
            check(marker.read_text() == str(exe.parent.parent / "share/ghostty"), "stale resources")
            owner = subprocess.check_output(
                ["gdbus", "call", "--session", "--dest", "org.freedesktop.DBus",
                 "--object-path", "/org/freedesktop/DBus",
                 "--method", "org.freedesktop.DBus.GetConnectionUnixProcessID", bus], text=True)
            check(f"uint32 {proc.pid}," in owner, f"wrong bus owner {owner}")
        check(all(p.poll() is None for p in processes), "early exit")
        check((ghost / "config.ghostty").read_text() == sentinel, "Ghostty config changed")
        print(json.dumps(dict(app_id=APP_ID, independent_owners=len(processes), config="isolated")))
    finally:
        for p in processes:
            if p.poll() is None:
                p.terminate()
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--upstream", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        run(args.binary.absolute(), args.upstream.absolute() if args.upstream else None, Path(tmp))
