#!/usr/bin/env python3
"""Drive automatic Recall with real Zsh commands on a private Xvfb display."""
import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import time

from benchmark import isolated_env
from input import xdo
from recall import wait_for
from smoke import require_xvfb


def native(binary, home, p10k=None):
    require_xvfb()
    env = isolated_env(home)
    for key in ("ZDOTDIR", "TMUX", "TMUX_PANE", "STY"):
        env.pop(key, None)
    env.update(SHELL="/usr/bin/zsh", XDG_RUNTIME_DIR=str(home), GSK_RENDERER="cairo")
    fixtures = {
        ".zshrc": "PROMPT='recall> '; unsetopt PROMPT_SP\nprint -r -- $$ > shell-ready\n",
        "compiler.sh": "printf 'compiler fixture λ\nsecond line\n' >&2\nexit 7\n",
        "wrapper.sh": "printf 'explicit wrapper fixture\n'\n",
        "foreground.sh": "sleep .2; echo foreground-fixture\n",
        "empty.sh": "/bin/true\n",
        "alternate.sh": r"printf '\033[?1049hopaque-tui\033[?1049l'" + "\n",
    }
    if p10k:
        fixtures[".zshrc"] = (
            "POWERLEVEL9K_DISABLE_CONFIGURATION_WIZARD=true\n"
            "POWERLEVEL9K_LEFT_PROMPT_ELEMENTS=(dir status)\n"
            "POWERLEVEL9K_RIGHT_PROMPT_ELEMENTS=()\n"
            f"source {shlex.quote(str(p10k))}\n"
            "(( ${+functions[p10k]} )) || exit 12\n"
            "print -r -- $$ > shell-ready\n"
        )
    for path, contents in fixtures.items():
        (home / path).write_text(contents, encoding="utf-8")

    def find(*args):
        try:
            return next(iter(xdo("search", "--onlyvisible", *args).splitlines()), None)
        except subprocess.CalledProcessError:
            return None

    def focus(window):
        xdo("windowraise", window, "windowfocus", "--sync", window)

    def click(view, x, y=537):
        xdo("mousemove", "--window", view, str(x), str(y), "click", "1")

    def clipboard():
        return subprocess.check_output(["xclip", "-selection", "clipboard", "-o"], timeout=4)

    def seed_clipboard():
        subprocess.run(["xclip", "-selection", "clipboard", "-i"],
                       input=b"untouched", check=True, timeout=4)

    def search(view, query):
        click(view, 185, 33)
        xdo("key", "ctrl+a", "BackSpace")
        xdo("type", "--clearmodifiers", query)
        time.sleep(.32)

    def run(command, settle=.25):
        focus(terminal)
        xdo("type", "--clearmodifiers", "--", command)
        xdo("key", "Return")
        time.sleep(settle)

    def open_view():
        focus(terminal)
        xdo("mousemove", "--window", terminal, "60", "85", "click", "3")
        time.sleep(.14)
        xdo("key", "Home", "Return")
        view = wait_for(lambda: find("--name", "^Alpaca Recall$"), "Recall window")
        focus(view)
        time.sleep(.25)
        return view

    def close_view():
        xdo("key", "Escape")
        wait_for(lambda: not find("--name", "^Alpaca Recall$"), "Recall dismissal")

    def copy(view, x):
        click(view, x)
        return clipboard()

    def start(log):
        ready = home / "shell-ready"
        ready.unlink(missing_ok=True)
        process = subprocess.Popen(
            [binary, "--gtk-single-instance=false", "--confirm-close-surface=false",
             "--command=/usr/bin/zsh", "--shell-integration=zsh",
             "--scrollback-limit-lines=6", "--keybind=ctrl+shift+x=close_surface"],
            env=env, cwd=home, stdout=log, stderr=log,
        )
        try:
            wait_for(lambda: ready.exists() and ready.stat().st_size, "Zsh prompt")
            terminal = wait_for(lambda: find("--pid", str(process.pid)), "terminal window")
            time.sleep(.5)
            return process, terminal, int(ready.read_text())
        except BaseException:
            process.terminate()
            process.wait(timeout=5)
            raise

    def close_terminal(process, shell_pid):
        focus(terminal)
        xdo("key", "ctrl+shift+x")
        assert process.wait(timeout=10) == 0
        wait_for(lambda: not Path(f"/proc/{shell_pid}").exists(), "Zsh cleanup")

    with (home / "app.log").open("wb") as log:
        process, terminal, shell_pid = start(log)
        try:
            run(r"printf 'off-by-default-fixture\n'")
            view = open_view()
            seed_clipboard()
            search(view, "off-by-default-fixture")
            assert copy(view, 656) == b"untouched"
            click(view, 76)
            close_view()

            command = r"printf 'alpaca-unique-error-7261\n'"
            run(command)
            run("/bin/sh ./compiler.sh")
            run("/bin/sh ./empty.sh", .1)
            run("/bin/echo unrelated-after", .1)
            run("seq 1 10000", .65)
            run("alpaca-recall /bin/sh ./wrapper.sh")
            run("(/bin/sleep .1; /bin/echo background-fixture) & /bin/sh ./foreground.sh", .5)
            run("/bin/sh ./alternate.sh")
            run("read -rs answer; print -r -- $answer")
            run("synthetic-hidden-input")
            xdo("windowsize", terminal, "870", "600")

            view = open_view()
            search(view, "alpaca-unique-error-7261")
            assert copy(view, 656) == b"alpaca-unique-error-7261\n"
            assert copy(view, 514).decode() == command
            search(view, "compiler fixture")
            assert copy(view, 656) == "compiler fixture λ\nsecond line\n".encode()
            assert copy(view, 514) == b"/bin/sh ./compiler.sh"
            search(view, "./empty.sh")
            assert copy(view, 514) == b"/bin/sh ./empty.sh"
            search(view, "./wrapper.sh")
            assert shlex.split(copy(view, 514).decode()) == ["/bin/sh", "./wrapper.sh"]
            click(view, 100, 106)
            xdo("key", "Down")
            assert shlex.split(copy(view, 514).decode()) == ["/bin/sh", "./wrapper.sh"]
            search(view, "explicit wrapper fixture")
            assert copy(view, 656) == b"explicit wrapper fixture\n"

            for needle in ("./foreground.sh", "./alternate.sh", "synthetic-hidden-input", "seq 1 10000"):
                search(view, needle)
                assert copy(view, 656) == b"explicit wrapper fixture\n", needle

            click(view, 219)  # Clear while automatic capture remains selected.
            search(view, "alpaca-unique-error-7261")
            assert copy(view, 656) == b"explicit wrapper fixture\n"
            close_view()
            run(r"printf 'after-clear-fixture\n'")
            view = open_view()
            search(view, "after-clear-fixture")
            assert copy(view, 656) == b"after-clear-fixture\n"
            click(view, 79)
            close_view()
            run(r"printf 'after-disable-fixture\n'")
            view = open_view()
            search(view, "after-disable-fixture")
            assert copy(view, 656) == b"after-clear-fixture\n"
            click(view, 330)  # Wrapper Only.
            close_view()
            run(r"printf 'outside-wrapper-fixture\n'")
            run("alpaca-recall /bin/echo wrapper-only-fixture")
            view = open_view()
            search(view, "wrapper-only-fixture")
            assert copy(view, 656) == b"wrapper-only-fixture\n"
            search(view, "outside-wrapper-fixture")
            assert copy(view, 656) == b"wrapper-only-fixture\n"
            click(view, 79)
            click(view, 76)
            close_view()
            run(r"printf 'memory-only-fixture\n'")
            view = open_view()
            search(view, "memory-only-fixture")
            assert copy(view, 656) == b"memory-only-fixture\n"
            close_view()
            close_terminal(process, shell_pid)
            process, terminal, shell_pid = start(log)
            view = open_view()
            seed_clipboard()
            search(view, "memory-only-fixture")
            assert copy(view, 656) == b"untouched"
            close_view()
            close_terminal(process, shell_pid)
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=5)

    print(json.dumps({"automatic_recall": "passed", "plain_printf": True,
                      "output_only_search": True, "unicode_multiline": True,
                      "wrapper_fallback": True, "wrapper_only_mode": True,
                      "ambiguous_output_withheld": True,
                      "clear_disable_restart": True, "child_cleanup": True}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--p10k", type=Path, help="path to a trusted Powerlevel10k theme")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="alpaca-auto-recall-") as tmp:
        native(args.binary.absolute(), Path(tmp), args.p10k.resolve() if args.p10k else None)
