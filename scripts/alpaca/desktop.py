#!/usr/bin/env python3
"""Register a private app prefix without changing system services."""
import argparse
from contextlib import ExitStack
import fcntl
import os
from pathlib import Path
import re
import stat
import subprocess

APP_ID = "io.github.SweetAlpac4.AlpacaTerminal"
DESKTOP = APP_ID + ".desktop"
STAGE = ".alpaca-terminal-registration"
MAX_ENTRY = 65536


def directory(stack, path, create=False, *, nofollow=True):
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC
    if nofollow:
        flags |= os.O_NOFOLLOW
    if create:
        path.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, flags)
    except FileNotFoundError:
        return path, None
    stack.callback(os.close, fd)
    return Path(f"/proc/{os.getpid()}/fd/{fd}"), fd


def read_entry(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, "rb") as file:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError(f"not a regular file: {path.name}")
        data = file.read(MAX_ENTRY + 1)
        if len(data) > MAX_ENTRY:
            raise ValueError(f"desktop entry exceeds {MAX_ENTRY} bytes")
        return data


def matches_link(path, target):
    try:
        if os.readlink(path) == str(target):
            return True
    except FileNotFoundError:
        return False
    raise ValueError("registration link differs from this prefix")


def staged_entry(stack, apps, create):
    parent = apps / STAGE
    if create:
        parent.mkdir(mode=0o700, exist_ok=True)
    stage, fd = directory(stack, parent)
    if fd is None:
        return None
    info = os.fstat(fd)
    if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
        raise ValueError("registration staging directory is not private")
    if set(os.listdir(fd)) - {DESKTOP}:
        raise ValueError("registration staging directory contains unfamiliar files")
    return stage / DESKTOP


def remove_stage(staged, apps, expected):
    data = read_entry(staged)
    if data is not None:
        if not expected.startswith(data):
            raise ValueError("staged entry differs from this prefix")
        staged.unlink()
    (apps / STAGE).rmdir()


def register(install, prefix):
    if os.geteuid() == 0 or not os.environ.get("HOME"):
        raise ValueError("run as a desktop user with HOME set")
    root = prefix.resolve(strict=True)
    if not re.fullmatch(r"/[a-zA-Z0-9_./+-]+", str(root)):
        raise ValueError("use a private prefix with simple path components and no spaces")
    exe = root / "bin/alpaca-terminal"
    icon = root / f"share/icons/hicolor/256x256/apps/{APP_ID}.png"
    template = read_entry(root / "share/applications" / DESKTOP)
    if template is None:
        raise ValueError("private app prefix has no desktop template")
    entry = (template.decode().replace("\r\n", "\n").replace("\r", "\n")
             .replace("Exec=alpaca-terminal", f"Exec={exe}")
             .replace("Icon=" + APP_ID, f"Icon={icon}")
             .replace("DBusActivatable=true", "DBusActivatable=false").encode())
    if len(entry) > MAX_ENTRY:
        raise ValueError("generated desktop entry is too large")
    if install and (exe.is_symlink() or icon.is_symlink() or not exe.is_file() or not os.access(exe, os.X_OK)
                    or not icon.is_file() or f"Exec={exe} ".encode() not in entry):
        raise ValueError("incomplete private app prefix")
    home = Path.home()
    xdg = os.environ.get("XDG_DATA_HOME")
    if not home.is_absolute() or (xdg and not Path(xdg).is_absolute()):
        raise ValueError("HOME and XDG_DATA_HOME must be absolute")

    with ExitStack() as stack:
        home, home_fd = directory(stack, home, nofollow=False)
        if home_fd is None:
            raise ValueError("HOME does not exist")
        fcntl.flock(home_fd, fcntl.LOCK_EX)
        local, _ = directory(stack, home / ".local", install)
        bin_dir, bin_fd = directory(stack, local / "bin", install)
        data, _ = directory(stack, Path(xdg), install, nofollow=False) if xdg else (
            directory(stack, local / "share", install))
        apps, apps_fd = directory(stack, data / "applications", install)
        if apps_fd is not None:
            # Separate homes may point to the same application directory.
            fcntl.flock(apps_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        link = bin_dir / "alpaca-terminal"
        desktop = apps / DESKTOP
        # Only the new desktop template owns the short command. An alpha
        # uninstall must leave any existing alpy command completely alone.
        commands = [link]
        if b"Name=ALpy" in entry.splitlines():
            commands.append(bin_dir / "alpy")
        linked = [path for path in commands if matches_link(path, exe)]
        existing = read_entry(desktop)
        if existing is not None and existing != entry:
            raise ValueError("desktop entry differs from this prefix")
        if linked and existing is None:
            raise ValueError("link has no matching desktop entry in this data directory")
        if install and len(linked) == len(commands):
            raise ValueError("registration is already installed")

        staged = staged_entry(stack, apps, False)
        if staged is not None:
            remove_stage(staged, apps, entry)
        if install:
            if existing is None:
                staged = staged_entry(stack, apps, True)
                with staged.open("xb") as file:
                    file.write(entry)
                    file.flush()
                    os.fsync(file.fileno())
                try:
                    subprocess.run(["desktop-file-validate", staged], check=True)
                except (OSError, subprocess.CalledProcessError):
                    remove_stage(staged, apps, entry)
                    raise
                # Publish a complete, validated entry without replacing a name.
                os.link(staged, desktop)
                os.fsync(apps_fd)
                remove_stage(staged, apps, entry)
            else:
                subprocess.run(["desktop-file-validate", desktop], check=True)
            # A previous invocation may have stopped after publishing the entry.
            os.fsync(apps_fd)
            for path in commands:
                if path not in linked:
                    path.symlink_to(exe)
                    os.fsync(bin_fd)
        else:
            if existing is None and staged is None:
                raise ValueError("there is no matching registration")
            for path in reversed(linked):
                if matches_link(path, exe):
                    path.unlink()
                    os.fsync(bin_fd)
            if existing is not None:
                if read_entry(desktop) != entry:
                    raise ValueError("desktop entry changed during removal")
                desktop.unlink()
            os.fsync(apps_fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "uninstall"))
    parser.add_argument("prefix", type=Path)
    args = parser.parse_args()
    try:
        register(args.action == "install", args.prefix)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
