"""Exercise both launchers in disposable homes, including syscall interruptions."""
import argparse
from collections import Counter
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from registration import APP, ROOT, verify

PYTHON = [sys.executable, "-B", ROOT / "scripts/alpaca/desktop.py"]
ENTRY = APP + ".desktop"
STAGE = ".alpaca-terminal-registration"
SYSCALLS = "mkdir,mkdirat,openat,write,fsync,link,linkat,symlink,symlinkat,unlink,unlinkat,rmdir,exit_group"


def make_prefix(prefix, *, short=False):
    template = prefix / "share/applications" / ENTRY
    template.parent.mkdir(parents=True)
    template.write_text("""[Desktop Entry]
Version=1.0
Name=Alpaca Terminal
Type=Application
TryExec=alpaca-terminal
Exec=alpaca-terminal --gtk-single-instance=true
Icon=io.github.SweetAlpac4.AlpacaTerminal
DBusActivatable=true
Actions=new-window;

[Desktop Action new-window]
Name=New Window
Exec=alpaca-terminal --gtk-single-instance=true
""")
    if short:
        template.write_text(template.read_text().replace("Name=Alpaca Terminal", "Name=ALpy"))
    exe = prefix / "bin/alpaca-terminal"
    exe.parent.mkdir()
    exe.write_text("#!/bin/sh\nexit 0\n")
    exe.chmod(0o755)
    icon = prefix / f"share/icons/hicolor/256x256/apps/{APP}.png"
    icon.parent.mkdir(parents=True)
    icon.touch()
    return prefix


class Sandbox:
    def __init__(self, home):
        self.home = home
        self.env = dict(HOME=str(home), PATH="/usr/bin:/bin", XDG_DATA_HOME=str(home / "data"),
                        XDG_CONFIG_HOME=str(home / "config"), LC_ALL="C.UTF-8")
        self.link = home / ".local/bin/alpaca-terminal"
        self.short = home / ".local/bin/alpy"
        self.desktop = home / "data/applications" / ENTRY
        self.stage = self.desktop.parent / STAGE
        self.config = home / "config/ghostty/config"
        self.config.parent.mkdir(parents=True)
        self.config.write_text("synthetic settings\n")

    def run(self, helper, action, prefix, expected=0, trace=(), **extra):
        result = subprocess.run([*trace, *helper, action, prefix], env=self.env | extra, cwd=self.home,
                                capture_output=True, timeout=10)
        if expected is not None:
            verify(result.returncode == expected, (action, result.returncode, result.stderr))
        verify(self.config.read_text() == "synthetic settings\n", "changed settings")
        return result

    def check(self, prefix=None):
        if prefix is None:
            verify(not any(os.path.lexists(p) for p in (self.link, self.short, self.desktop, self.stage)),
                   "registration or staging remains")
        else:
            exe = prefix / "bin/alpaca-terminal"
            verify(self.link.readlink() == exe, "link differs")
            template = (prefix / "share/applications" / ENTRY).read_text()
            if "Name=ALpy" in template.splitlines():
                verify(self.short.readlink() == exe, "short link differs")
            text = self.desktop.read_text()
            verify(f"TryExec={exe}\n" in text and text.count(f"\nExec={exe} ") == 2 and
                   "DBusActivatable=false" in text and not self.stage.exists(), "entry differs")


@contextmanager
def fresh(root):
    with tempfile.TemporaryDirectory(dir=root) as home:
        yield Sandbox(Path(home))


def checkpoints(trace):
    counts = Counter()
    for line in trace.read_text().splitlines():
        match = re.match(r"(\w+)\(", line)
        if not match:
            continue
        call = match[1]
        counts[call] += 1
        if call == "exit_group":
            yield call, counts[call]
        elif re.search(r"\s= [0-9]", line) and (call != "openat" or "O_EXCL" in line):
            yield call, counts[call]


def faults(root, helper, other, prefix, action):
    trace = root / "trace"
    strace = ["strace", "-qq", "-y", "-o", trace, "-e", f"trace={SYSCALLS}"]
    with fresh(root) as box:
        if action == "uninstall":
            box.run(helper, "install", prefix)
        box.run(helper, action, prefix, trace=strace)
        points = list(checkpoints(trace))
    verify(len(points) >= (13 if action == "install" else 5), points)
    results = Counter()
    for call, index in points:
        for mode in ("SIGKILL", "EIO"):
            if mode == "EIO" and call == "exit_group":
                continue
            with fresh(root) as box:
                if action == "uninstall":
                    box.run(helper, "install", prefix)
                fault = "signal=SIGKILL" if mode == "SIGKILL" else "error=EIO"
                result = box.run(helper, action, prefix, None,
                                 [*strace, "-e", f"inject={call}:{fault}:when={index}"])
                marker = "killed by SIGKILL" if mode == "SIGKILL" else "INJECTED"
                verify(result.returncode != 0 and marker in trace.read_text(), (call, index, mode))
                short = "Name=ALpy" in (prefix / "share/applications" / ENTRY).read_text().splitlines()
                complete = box.desktop.exists() and box.link.is_symlink() and (
                    not short or box.short.is_symlink())
                if action == "install" and complete:
                    box.check(prefix)
                elif action == "install":
                    box.run(other, "install", prefix)
                    box.check(prefix)
                if os.path.lexists(box.desktop) or box.stage.exists():
                    box.run(other, "uninstall", prefix)
                box.check()
                results[mode] += 1
    return results


def cases(root, helper, other, first, second):
    with fresh(root) as box:
        box.run(helper, "install", first)
        box.run(helper, "install", first, 2)
        box.run(helper, "uninstall", second, 2)
        box.run(other, "install", first, 2, XDG_DATA_HOME=str(box.home / "other"))
        box.run(other, "uninstall", first, 2, XDG_DATA_HOME=str(box.home / "other"))
        box.check(first)
        box.run(other, "uninstall", first)
        box.check()
        box.run(helper, "install", first, 2, XDG_DATA_HOME="relative")
        box.run(helper, "install", first, XDG_DATA_HOME="")
        box.run(other, "uninstall", first, XDG_DATA_HOME="")
        box.check()

    with fresh(root) as box:
        box.run(helper, "install", first, 2, HOME="")
        box.check()
        box.run(helper, "install", first)
        box.link.unlink()
        # Path equality normalizes "./" and repeated separators. A changed
        # symlink, even one that still resolves, belongs to the user.
        changed = str(first) + "/./bin/alpaca-terminal"
        box.link.symlink_to(changed)
        box.run(helper, "uninstall", first, 2)
        verify(os.readlink(box.link) == changed and box.desktop.exists(), "removed edited link")

    for name in ("bin/alpaca-terminal", f"share/icons/hicolor/256x256/apps/{APP}.png"):
        with fresh(root) as box:
            bad = make_prefix(box.home / "bad")
            asset = bad / name
            asset.unlink()
            asset.symlink_to(first / name)
            box.run(helper, "install", bad, 2)
            box.check()

    for target in ("link", "desktop", "parent", "stage", "stage_symlink", "malformed_stage"):
        with fresh(root) as box:
            sentinel = box.home / "foreign"
            sentinel.write_text("foreign\n")
            if target == "link":
                box.link.parent.mkdir(parents=True)
                box.link.symlink_to(box.home / "dangling")
            elif target == "desktop":
                box.desktop.parent.mkdir(parents=True)
                box.desktop.symlink_to(sentinel)
            elif target == "parent":
                box.desktop.parent.parent.mkdir()
                box.desktop.parent.symlink_to(box.home, target_is_directory=True)
            else:
                box.stage.mkdir(parents=True, mode=0o700)
                if target == "stage":
                    (box.stage / "foreign").write_text("foreign\n")
                elif target == "stage_symlink":
                    (box.stage / ENTRY).symlink_to(sentinel)
                else:
                    (box.stage / ENTRY).write_text("foreign\n")
            before = {p: p.lstat().st_ino for p in box.home.rglob("*")}
            for action in ("install", "uninstall"):
                box.run(helper, action, first, 2)
                verify(all(p.lstat().st_ino == ino for p, ino in before.items()), target)
                verify(sentinel.read_text() == "foreign\n", target)

    with fresh(root) as box:
        box.desktop.parent.mkdir(parents=True)
        box.desktop.parent.chmod(0o500)
        try:
            box.run(helper, "install", first, 2)
            box.check()
        finally:
            box.desktop.parent.chmod(0o700)
        box.run(helper, "install", first)
        box.desktop.parent.chmod(0o500)
        try:
            box.run(helper, "uninstall", first, 2)
            verify(box.desktop.is_file(), "lost desktop from read-only directory")
        finally:
            box.desktop.parent.chmod(0o700)
        box.run(other, "uninstall", first)
        box.check()

    with fresh(root) as box:
        bad = make_prefix(box.home / "bad")
        icon = bad / f"share/icons/hicolor/256x256/apps/{APP}.png"
        icon.unlink()
        box.run(helper, "install", bad, 2)
        box.check()
        icon.touch()
        with (bad / "share/applications" / ENTRY).open("a") as stream:
            stream.write("Type=Invalid\n")
        box.run(helper, "install", bad, 2)
        box.check()
        box.run(helper, "install", first, 2, PATH=str(box.home))
        box.check()

    with fresh(root) as box:
        box.run(helper, "install", first)
        canonical = box.desktop.read_bytes()
        box.desktop.write_bytes(canonical + b"# user edit\n")
        for action in ("install", "uninstall"):
            box.run(helper, action, first, 2)
            verify(box.desktop.read_bytes().endswith(b"# user edit\n"), "lost user edit")
            verify(box.link.is_symlink(), "lost link")
        box.desktop.write_bytes(canonical)
        box.link.unlink()
        box.stage.mkdir(mode=0o700)
        (box.stage / ENTRY).write_bytes(canonical[:40])
        box.run(other, "install", first)
        box.check(first)
        box.run(helper, "uninstall", first)
        box.check()

    for rival in (first, second):
        with fresh(root) as box:
            jobs = ((helper, first), (other, rival))
            children = [subprocess.Popen([*cmd, "install", prefix], cwd=box.home, env=box.env,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                        for cmd, prefix in jobs]
            for child in children:
                child.communicate(timeout=10)
            verify(sorted(child.returncode for child in children) == [0, 2], "competing installs")
            winner = next(prefix for child, (_, prefix) in zip(children, jobs) if child.returncode == 0)
            box.check(winner)
            box.run(other, "uninstall", winner)
            box.check()


def alias_cases(root, helper, other, current, legacy):
    with fresh(root) as box:
        box.short.parent.mkdir(parents=True)
        box.short.write_text("unrelated command")
        box.run(helper, "install", current, 2)
        verify(not box.desktop.exists() and not box.link.exists(), "partial conflicting install")
        box.run(helper, "install", legacy)
        box.run(other, "uninstall", legacy)
        verify(box.short.read_text() == "unrelated command", "touched unrelated command")
        box.short.unlink()
        box.run(helper, "install", current)
        box.short.unlink()
        box.short.symlink_to(root / "foreign")
        box.run(other, "uninstall", current, 2)
        verify(box.link.is_symlink() and box.desktop.is_file(), "lost original registration")
        box.short.unlink()
        box.run(other, "install", current)
        box.check(current)
        box.link.unlink()
        box.run(helper, "install", current)
        box.check(current)
        box.run(other, "uninstall", current)
        box.check()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rust", type=Path)
    parser.add_argument("--legacy", type=Path, help="alpha desktop.py from a verified archive")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        first, second = (make_prefix(root / name) for name in ("first", "second"))
        current = make_prefix(root / "current", short=True)
        rust = [args.rust.resolve()]
        for name, helper, other in (("python", PYTHON, rust), ("rust", rust, PYTHON)):
            cases(root, helper, other, first, second)
            alias_cases(root, helper, other, current, first)
            for layout, prefix in (("alpha", first), ("alpy", current)):
                for action in ("install", "uninstall"):
                    print(json.dumps(dict(helper=name, layout=layout, action=action,
                                          injected=faults(root, helper, other, prefix, action))))
            if args.legacy:
                # Original Python and both new helpers use the same two files.
                legacy = [sys.executable, "-B", args.legacy.resolve()]
                with fresh(root) as box:
                    for installer, remover in ((legacy, helper), (helper, legacy)):
                        box.run(installer, "install", first)
                        box.check(first)
                        box.run(remover, "uninstall", first)
                        box.check()
                print(json.dumps(dict(helper=name, alpha_interop="passed")))


if __name__ == "__main__":
    main()
