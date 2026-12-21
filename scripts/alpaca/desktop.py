#!/usr/bin/env python3
"""Register a private app prefix without changing system services."""
import argparse
import os
from pathlib import Path
import re
import subprocess

APP_ID = "io.github.SweetAlpac4.AlpacaTerminal"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "uninstall"))
    parser.add_argument("prefix", type=Path)
    args = parser.parse_args()
    root = args.prefix.resolve(strict=True)
    if not re.fullmatch(r"/[a-zA-Z0-9_./+-]+", str(root)):
        parser.error("use a private prefix with simple path components and no spaces")
    exe = root / "bin/alpaca-terminal"
    icon = root / f"share/icons/hicolor/256x256/apps/{APP_ID}.png"
    link = Path.home() / ".local/bin/alpaca-terminal"
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    if not data.is_absolute():
        parser.error("XDG_DATA_HOME must be absolute")
    desktop = data / "applications" / (APP_ID + ".desktop")
    text = (root / "share/applications" / desktop.name).read_text()
    text = text.replace("Exec=alpaca-terminal", f"Exec={exe}")
    text = text.replace("Icon=" + APP_ID, f"Icon={icon}")
    text = text.replace("DBusActivatable=true", "DBusActivatable=false")
    if args.action == "uninstall":
        if (not link.is_symlink() or link.readlink() != exe or desktop.is_symlink()
                or desktop.read_text() != text):
            parser.error("registration differs from this prefix, refusing removal")
        desktop.unlink()
        link.unlink()
        return
    if not os.access(exe, os.X_OK) or not icon.is_file() or f"Exec={exe} " not in text:
        parser.error("incomplete private app prefix")
    for path in (link, desktop):
        if path.exists() or path.is_symlink():
            parser.error(f"refusing to replace {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(exe)
    try:
        with desktop.open("x") as file:
            file.write(text)
        subprocess.run(["desktop-file-validate", desktop], check=True)
    except BaseException:
        if link.is_symlink() and link.readlink() == exe:
            link.unlink()
        if not desktop.is_symlink() and desktop.exists() and desktop.read_text() == text:
            desktop.unlink()
        raise


if __name__ == "__main__":
    main()
