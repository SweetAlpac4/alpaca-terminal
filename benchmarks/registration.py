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


def check_registration(home, desktop, prefix=None):
    """Validate the published layout independently of the helper's template test."""
    commands = home / ".local/bin"
    short = commands / "alpy"
    long = commands / "alpaca-terminal"
    verify(not os.path.lexists(desktop.parent / ".alpaca-terminal-registration"),
           "staging directory remains")
    if prefix is None:
        verify(not any(os.path.lexists(p) for p in (long, short, desktop)), "registration remains")
        return

    exe = prefix / "bin/alpaca-terminal"
    verify(os.readlink(long) == str(exe) and os.access(exe, os.X_OK), "wrong long command")
    text = desktop.read_text()
    verify(not desktop.is_symlink() and f"TryExec={exe}\n" in text
           and text.count(f"\nExec={exe} ") == 2 and "DBusActivatable=false" in text,
           "wrong desktop entry")
    if os.path.lexists(prefix / "bin/alpy"):
        verify(os.readlink(prefix / "bin/alpy") == "alpaca-terminal", "wrong packaged alias")
        verify("Name=ALpy" in text.splitlines() and os.readlink(short) == str(exe),
               "wrong short command")
    else:
        verify("Name=ALpy" not in text.splitlines() and not os.path.lexists(short),
               "unexpected short command layout")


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
        check_registration(home, desktop, prefix)
        if (prefix / "bin/alpy").is_symlink():
            versions = [subprocess.check_output([link.with_name(name), "+version"], env=env,
                                                cwd=home, timeout=8)
                        for name in ("alpaca-terminal", "alpy")]
            verify(versions[0] == versions[1] and versions[0].startswith(b"ALpy "), "wrong version")
        output = subprocess.check_output([link, "+show-config"], env=env, cwd=home,
                                         timeout=8, text=True)
        verify("font-size = 19" in output.splitlines(), "wrong config")
        register("uninstall", prefix, 0)
        check_registration(home, desktop)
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
