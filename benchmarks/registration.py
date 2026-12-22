"""Check launcher replacement and rollback for two trusted private prefixes."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
APP = "io.github.SweetAlpac4.AlpacaTerminal"


def verify(condition, message):
    if not condition:
        raise RuntimeError(message)


def exercise(home, previous, current, helper=None):
    if helper is None:
        helper = [sys.executable, ROOT / "scripts/alpaca/desktop.py"]
    env = dict(HOME=str(home), PATH="/usr/bin:/bin", XDG_DATA_HOME=str(home / "data"),
               XDG_CONFIG_HOME=str(home / "config"))
    link = home / ".local/bin/alpaca-terminal"
    desktop = home / "data/applications" / (APP + ".desktop")
    config = home / "config/alpaca-terminal/config.ghostty"
    config.parent.mkdir(parents=True)
    sentinel = "font-size = 19\n"
    config.write_text(sentinel)

    def register(command, prefix, expected):
        result = subprocess.run([*helper, command, prefix],
                                env=env, cwd=home, capture_output=True, timeout=8)
        verify(result.returncode == expected, (command, result.stderr))

    for phase, prefix, other in (("initial", previous, current), ("upgrade", current, previous),
                                 ("rollback", previous, current)):
        register("install", prefix, 0)
        register("install", prefix, 2)
        register("uninstall", other, 2)
        exe = prefix / "bin/alpaca-terminal"
        verify(link.resolve() == exe and os.access(exe, os.X_OK), "wrong link")
        text = desktop.read_text()
        verify(f"TryExec={exe}\n" in text and text.count(f"\nExec={exe} ") == 2 and
               "DBusActivatable=false" in text, "wrong launcher")
        output = subprocess.check_output([link, "+show-config"], env=env, cwd=home,
                                         timeout=8, text=True)
        verify("font-size = 19" in output.splitlines(), "wrong config")
        register("uninstall", prefix, 0)
        verify(not os.path.lexists(link) and not os.path.lexists(desktop), "registration remains")
        verify(config.read_text() == sentinel and not (home / "config/ghostty").exists(),
               "configuration changed")
        print(json.dumps(dict(phase=phase, registration="passed")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("--helper", type=Path, help="executable registration helper")
    args = parser.parse_args()
    if args.previous.samefile(args.current):
        parser.error("supply distinct prefixes")
    with tempfile.TemporaryDirectory() as tmp:
        exercise(Path(tmp), args.previous.resolve(), args.current.resolve(),
                 [args.helper.resolve()] if args.helper else None)
