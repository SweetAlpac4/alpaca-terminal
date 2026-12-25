#!/usr/bin/env python3
"""Exercise real Recall commands with a private PTY or the private Xvfb UI."""
import argparse
import errno
import json
import os
from pathlib import Path
import pty
import shlex
import signal
import socket
import struct
import subprocess
import tempfile
import time

from benchmark import isolated_env
from input import xdo
from smoke import require_xvfb


def wait_for(predicate, description, seconds=10):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        result = predicate()
        if result:
            return result
        time.sleep(.05)
    raise RuntimeError(f"timed out waiting for {description}")


def run_helper(binary, home, env, args, socket_listener, expected_code, expected_output,
               *, kind=0, expected_terminal=None):
    """Run one command on a genuine foreground PTY and decode its result."""
    started_at = int(time.time())
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(home)
        os.execve(binary, [binary, "--alpaca-recall-run", *args], env)
    # These fixtures are deliberately bounded. Drain the PTY independently
    # so a full display buffer does not block the helper.
    os.set_blocking(fd, False)
    transcript = bytearray()
    status = None
    eof = False

    def completed():
        nonlocal status, eof
        try:
            data = os.read(fd, 65536)
            transcript.extend(data)
            eof = not data
        except BlockingIOError:
            pass
        except OSError as exc:
            if exc.errno != errno.EIO:  # Linux PTY slave was closed.
                raise
            eof = True
        if status is None:
            child, value = os.waitpid(pid, os.WNOHANG)
            if child:
                status = value
        return status is not None and eof

    try:
        wait_for(completed, "helper exit")
        assert os.waitstatus_to_exitcode(status) == expected_code
        if expected_terminal is not None:
            assert expected_terminal.replace(b"\n", b"\r\n") in transcript
    finally:
        os.close(fd)
        if status is None:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)

    if socket_listener is None:
        return
    packet = socket_listener.recv(24 * 1024)
    token, version, exit_code, output_kind, reserved, started, command_len, cwd_len = (
        struct.unpack("<16sBBBBqHH", packet[:32])
    )
    assert token == bytes.fromhex(env["ALPACA_RECALL_CHANNEL"])[16:]
    assert (version, exit_code, output_kind, reserved) == (1, expected_code, kind, 0)
    assert started_at <= started <= int(time.time())
    command, cwd, output = (
        packet[32:32 + command_len],
        packet[32 + command_len:32 + command_len + cwd_len],
        packet[32 + command_len + cwd_len:],
    )
    assert shlex.split(command.decode()) == args
    assert cwd.decode() == str(home)
    assert output == expected_output


def transport(binary, home):
    env = isolated_env(home)
    token = os.urandom(32).hex()
    env["ALPACA_RECALL_CHANNEL"] = token
    address = "\0alpaca-recall-" + token[:32]

    # No receiver is bound. The helper must refuse before running the command.
    run_helper(binary, home, env, ["/bin/touch", "forbidden"], None, 125, b"")
    assert not (home / "forbidden").exists()

    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as listener:
        listener.bind(address)
        listener.settimeout(2)
        run_helper(binary, home, env, ["/bin/sh", "-c", "echo success"], listener, 0,
                   b"success\n", expected_terminal=b"success\n")
        run_helper(binary, home, env, ["/bin/sh", "-c", "echo 'compiler λ' >&2; exit 7"],
                   listener, 7, "compiler λ\n".encode())
        for _ in range(8):
            run_helper(binary, home, env, ["/bin/true"], listener, 0, b"")

        output = "多行 λ\n".encode() * 512
        command = ["python3", "-c", "print('多行 λ\\n' * 512, end='')"]
        run_helper(binary, home, env, command, listener, 0, output, expected_terminal=output)
        run_helper(binary, home, env, ["python3", "-c", "print('A' * 20000)"],
                   listener, 0, b"", kind=1, expected_terminal=b"A" * 20000)
        run_helper(binary, home, env, ["/bin/sh", "-c", "printf '\\033[?1049h\\033[?1049l'"],
                   listener, 0, b"", kind=2, expected_terminal=b"\x1b[?1049h\x1b[?1049l")
        # The private pipe stays open in a descendant after the direct child
        # has exited. Retain status but withhold the ambiguous output.
        run_helper(binary, home, env, ["/bin/sh", "-c", "sleep 1 & echo parent"],
                   listener, 0, b"", kind=3, expected_terminal=b"parent\n")
        # The command receives neither a working stdin nor /dev/tty.
        code = (
            "import errno, os, sys\n"
            "assert sys.stdin.read() == ''\n"
            "assert 'ALPACA_RECALL_CHANNEL' not in os.environ\n"
            "try:\n"
            "    os.open('/dev/tty', os.O_RDONLY)\n"
            "except OSError as exc:\n"
            "    assert exc.errno == errno.ENXIO\n"
            "else:\n"
            "    raise AssertionError('unexpected controlling terminal')\n"
        )
        run_helper(binary, home, env, ["python3", "-c", code], listener, 0, b"")
        # Failed exec and signaled commands have no completed record.
        run_helper(binary, home, env, ["/nonexistent-recall-fixture"], None, 127, b"")
        run_helper(binary, home, env, ["/bin/sh", "-c", "kill -TERM $$"], None, 143, b"")
        listener.settimeout(.15)
        try:
            listener.recv(1)
        except TimeoutError:
            pass
        else:
            raise AssertionError("signaled command unexpectedly published")

    print(json.dumps({"recall_transport": "passed", "cases": 18}))


def native(binary, home):
    require_xvfb()
    env = isolated_env(home)
    env.update(SHELL="/usr/bin/zsh", XDG_RUNTIME_DIR=str(home), GSK_RENDERER="cairo")
    env.pop("ZDOTDIR", None)
    (home / ".zshrc").write_text(
        "PROMPT='recall> '; unsetopt PROMPT_SP\n"
        "whence -w alpaca-recall > recall-function\n"
        "print -r -- $$ > recall-shell\n",
        encoding="utf-8",
    )

    (home / "compile-fixture.sh").write_bytes(
        "printf 'synthetic AX9 compiler fault λ\nsecond line\n' >&2\nexit 7\n".encode()
    )
    (home / "separate-fixture.sh").write_text("sleep .3\necho separate-output\n", encoding="utf-8")
    (home / "hold-fixture.sh").write_text("echo $$ > capture-pid\nexec sleep 60\n", encoding="utf-8")

    with (home / "app.log").open("wb") as log:
        process = subprocess.Popen(
            [binary, "--gtk-single-instance=false", "--confirm-close-surface=false",
             "--shell-integration=zsh", "--scrollback-limit-lines=6",
             "--keybind=ctrl+shift+x=close_surface"],
            env=env, cwd=home, stdout=log, stderr=log,
        )

        def find_window(*predicate):
            try:
                windows = xdo("search", "--onlyvisible", *predicate).splitlines()
                return windows[0] if windows else None
            except subprocess.CalledProcessError:
                return None

        def focus(window):
            xdo("windowraise", window, "windowfocus", "--sync", window)

        def show_recall():
            focus(terminal)
            xdo("mousemove", "--window", terminal, "60", "85", "click", "3")
            time.sleep(.15)
            xdo("key", "Home", "Return")
            view = wait_for(lambda: find_window("--name", "^Alpaca Recall$"), "Recall window")
            focus(view)
            time.sleep(.35)
            return view

        def search(view, value):
            xdo("mousemove", "--window", view, "185", "33", "click", "1")
            xdo("key", "ctrl+a")
            xdo("type", "--clearmodifiers", value)
            time.sleep(.35)

        def click(view, x, y=537):
            xdo("mousemove", "--window", view, str(x), str(y), "click", "1")

        def clipboard():
            return subprocess.check_output(["xclip", "-selection", "clipboard", "-o"], timeout=4)

        def run(command, expected):
            result = home / "recall-status"
            result.unlink(missing_ok=True)
            focus(terminal)
            xdo("type", "--clearmodifiers", "--", f"{command}; print -r -- $? > recall-status")
            xdo("key", "Return")
            wait_for(lambda: result.exists() and result.stat().st_size, "command status")
            assert int(result.read_text()) == expected

        try:
            wait_for((home / "recall-shell").exists, "Zsh prompt")
            shell_pid = int((home / "recall-shell").read_text())
            assert (home / "recall-function").read_text().strip() == "alpaca-recall: function"
            terminal = wait_for(lambda: find_window("--pid", str(process.pid)), "terminal window")
            time.sleep(.5)
            view = show_recall()
            click(view, 76)
            xdo("mousemove", "--window", view, "185", "33", "click", "1")
            xdo("key", "Escape")
            wait_for(lambda: not find_window("--name", "^Alpaca Recall$"), "viewer close")

            run("alpaca-recall /bin/sh ./compile-fixture.sh", 7)
            run("alpaca-recall /bin/true", 0)
            run("alpaca-recall /bin/sh -c 'echo later-output'", 0)
            run("(sleep .1; echo unrelated-background) & alpaca-recall /bin/sh ./separate-fixture.sh", 0)
            run("printf '\\033]133;C\\007plain-uncaptured\\033]133;D;0\\007\\n'; seq 1 250", 0)
            xdo("windowsize", terminal, "870", "600")

            view = show_recall()
            search(view, "ax9 compiler fault")
            click(view, 656)
            assert clipboard() == "synthetic AX9 compiler fault λ\nsecond line\n".encode()
            click(view, 514)
            copied_command = shlex.split(clipboard().decode())
            assert copied_command == ["/bin/sh", "./compile-fixture.sh"]
            search(view, "separate-output")
            click(view, 656)
            assert clipboard() == b"separate-output\n"
            search(view, "plain-uncaptured")
            click(view, 656)
            assert clipboard() == b"separate-output\n"
            click(view, 221)  # Clear History.
            search(view, "ax9 compiler fault")
            click(view, 656)
            assert clipboard() == b"separate-output\n"
            xdo("key", "Escape")
            wait_for(lambda: not find_window("--name", "^Alpaca Recall$"), "viewer close after clear")
            run("alpaca-recall /bin/echo fresh-after-clear", 0)
            view = show_recall()
            search(view, "fresh-after-clear")
            click(view, 656)
            assert clipboard() == b"fresh-after-clear\n"
            click(view, 79)  # Disable and Clear.
            search(view, "fresh-after-clear")
            click(view, 656)
            assert clipboard() == b"fresh-after-clear\n"
            xdo("key", "Escape")
            wait_for(lambda: not find_window("--name", "^Alpaca Recall$"), "viewer close after disable")
            run("alpaca-recall /bin/touch must-not-run", 125)
            assert not (home / "must-not-run").exists()
            view = show_recall()
            click(view, 76)
            xdo("key", "Escape")
            wait_for(lambda: not find_window("--name", "^Alpaca Recall$"), "viewer close after enable")
            focus(terminal)
            xdo("type", "alpaca-recall /bin/sh ./hold-fixture.sh")
            xdo("key", "Return")
            capture_pid_file = home / "capture-pid"
            wait_for(lambda: capture_pid_file.exists() and capture_pid_file.stat().st_size, "active capture")
            capture_pid = int(capture_pid_file.read_text())
            assert Path(f"/proc/{capture_pid}").is_dir()
            xdo("key", "ctrl+shift+x")
            assert process.wait(timeout=10) == 0
            wait_for(lambda: not Path(f"/proc/{shell_pid}").exists(), "shell cleanup")
            wait_for(lambda: not Path(f"/proc/{capture_pid}").exists(), "captured child cleanup")
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=5)

    print(json.dumps({"recall_native": "passed", "output_copy": True, "command_copy": True,
                      "isolated_background": True, "resized": True, "pruned": True,
                      "clear_keeps_capture": True, "clear_and_disable": True,
                      "active_capture_cleanup": True, "child_cleanup": True}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--transport", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="alpaca-recall-") as tmp:
        (transport if args.transport else native)(args.binary.absolute(), Path(tmp))
