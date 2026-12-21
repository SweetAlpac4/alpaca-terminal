#!/usr/bin/env python3
"""Paired Linux terminal trials. Capture process costs and PTY parser latency."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import select
import subprocess
import sys
import tempfile
import time


FLAGS = ["--gtk-single-instance=false", "--window-width=100", "--window-height=32"]
BLOCK_BYTES = 1024 * 81
TICKS = os.sysconf("SC_CLK_TCK")

# Exchange control messages outside the PTY. The only PTY traffic is the
# workload and a cursor-position query queued after its last line.
CHILD = r"""
import os, re, sys, termios, tty

rx = os.open(sys.argv[1], os.O_RDONLY)
tx = os.open(sys.argv[2], os.O_WRONLY)
block = (b"0123456789" * 8 + b"\n") * 1024
saved = termios.tcgetattr(0)
try:
    tty.setcbreak(0)
    cols, rows = os.get_terminal_size(1)
    os.write(tx, f"{cols}x{rows}".encode())
    while True:
        action = os.read(rx, 1)
        if action == b"G":
            cols, rows = os.get_terminal_size(1)
            os.write(tx, f"{cols}x{rows}".encode())
            continue
        if action == b"W":
            for _ in range(int(sys.argv[3])):
                sys.stdout.buffer.write(block)
        elif action == b"I":
            import base64
            sys.stdout.buffer.write(b"\x1b[?1049h\x1b[?25l")
            data = base64.b64encode((b"\xff\0\0" * 12 + b"\0\xff\0" * 12) * 24)
            for n in range(1, 257):
                packet = f"\x1b[H\x1b_Ga=T,q=2,i={n},f=24,s=24,v=24,c=12,r=6;".encode()
                sys.stdout.buffer.write(packet + data + b"\x1b\\")
        else:
            break
        sys.stdout.buffer.write(b"\x1b[6n")
        sys.stdout.buffer.flush()
        response = b""
        while len(response) < 64 and not response.endswith(b"R"):
            byte = os.read(0, 1)
            if not byte:
                break
            response += byte
        if not re.fullmatch(rb"\x1b\[\d+;\d+R", response):
            raise RuntimeError("missing or invalid cursor-position response")
        os.write(tx, b"D")
finally:
    termios.tcsetattr(0, termios.TCSANOW, saved)
"""


def memory_kib(path):
    values = {}
    for line in path.read_text().splitlines():
        if line.endswith(" kB"):
            key, value, _ = line.split()
            values[key.rstrip(":")] = int(value)
    return values


def sample(pid):
    proc = Path("/proc") / str(pid)
    # Skip the process name, which may itself contain parentheses or spaces.
    fields = (proc / "stat").read_text().rsplit(")", 1)[1].split()
    instant = time.monotonic_ns()
    mem = memory_kib(proc / "smaps_rollup")
    return dict(
        monotonic_ns=instant,
        cpu_ticks=int(fields[11]) + int(fields[12]),
        threads=int(fields[17]),
        fds=len(list((proc / "fd").iterdir())),
        rss_kib=mem["Rss"],
        pss_kib=mem["Pss"],
        uss_kib=mem["Private_Clean"] + mem["Private_Dirty"],
        private_hugetlb_kib=mem.get("Private_Hugetlb", 0),
    )


def receive(process, fd, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if select.select([fd], [], [], 0.1)[0]:
            return os.read(fd, 128)
        if process.poll() is not None:
            raise RuntimeError(f"terminal exited early ({process.returncode})")
    raise TimeoutError("timed out waiting for PTY child")


def isolated_env(home):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GHOSTTY_", "ALPACA_"))}
    # Keep the display connection even when Xlib normally uses $HOME.
    if (Path.home() / ".Xauthority").exists():
        env.setdefault("XAUTHORITY", str(Path.home() / ".Xauthority"))
    env["HOME"] = str(home)
    for name in ("CONFIG", "CACHE", "STATE", "DATA"):
        root = home / name.lower()
        root.mkdir(exist_ok=True)
        env[f"XDG_{name}_HOME"] = str(root)
    return env


def measure(args, binary, home, send, ack, command, report):
    env = isolated_env(home)
    start = time.monotonic_ns()
    process = subprocess.Popen(
        [binary, *FLAGS, "-e", *command], env=env, cwd=home,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
    )
    try:
        geometry = receive(process, ack, args.timeout).decode("ascii")
        ready = time.monotonic_ns()
        report("ready", pid=process.pid, geometry=geometry, startup_ns=ready - start)
        previous = None

        def record(phase, **data):
            nonlocal previous
            current = sample(process.pid)
            if previous:
                duration = current["monotonic_ns"] - previous["monotonic_ns"]
                ticks = current["cpu_ticks"] - previous["cpu_ticks"]
                data["cpu_percent_one_core"] = 100 * ticks * 1e9 / (TICKS * duration)
            report(phase, **current, **data)
            previous = current

        time.sleep(1)
        os.write(send, b"G")
        actual = receive(process, ack, args.timeout).decode("ascii")
        if not args.geometry:
            args.geometry = actual
        if actual != args.geometry or int(actual.split("x")[0]) < 80:
            raise RuntimeError(f"expected a stable PTY of {args.geometry}, got {actual}")
        record("baseline", geometry=actual)
        time.sleep(3)
        record("idle")
        deadline = time.monotonic() + args.soak
        batch = 0
        while True:
            batch += 1
            begin = time.monotonic_ns()
            os.write(send, b"W")
            if receive(process, ack, args.timeout) != b"D":
                raise RuntimeError("unexpected PTY child response")
            elapsed = time.monotonic_ns() - begin
            size = BLOCK_BYTES * args.blocks
            record("output", batch=batch, bytes_written=size, parser_ns=elapsed,
                   mib_per_second=size * 1e9 / elapsed / 2**20)
            time.sleep(1)
            record("settled", batch=batch)
            if time.monotonic() >= deadline:
                break
        if args.graphics:
            from smoke import pixels
            begin = time.monotonic_ns()
            os.write(send, b"I")
            if receive(process, ack, args.timeout) != b"D":
                raise RuntimeError("graphics handshake failed")
            record("graphics", images=256, parser_ns=time.monotonic_ns() - begin)
            spans = pixels(True)
            time.sleep(1)
            record("presented", spans=spans)
        os.write(send, b"Q")
        status = process.wait(timeout=args.timeout)
        if status:
            raise RuntimeError(f"terminal exit status {status}")
        report("exit", status=status)
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def trial(args, binary, home, report):
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        send, ack = Path(tmp) / "request", Path(tmp) / "reply"
        os.mkfifo(send)
        os.mkfifo(ack)
        command = [sys.executable, "-I", "-S", "-c", CHILD, send, ack, str(args.blocks)]
        with send.open("r+b", buffering=0) as tx, ack.open("r+b", buffering=0) as rx:
            measure(args, binary, home, tx.fileno(), rx.fileno(), command, report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("alpaca", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="new JSONL file")
    parser.add_argument("--trials", type=int, default=5, help="paired repetitions")
    parser.add_argument("--blocks", type=int, default=128, help="1024-line blocks per batch")
    parser.add_argument("--timeout", type=int, default=60, help="seconds per handshake")
    parser.add_argument("--soak", type=int, default=0, help="minimum output phase seconds per run")
    parser.add_argument("--graphics", action="store_true", help="Kitty workload and Xvfb pixel test")
    args = parser.parse_args()
    args.geometry = None
    if args.graphics:
        from smoke import require_xvfb
        require_xvfb()
    if args.trials < 2 or args.blocks < 1 or args.timeout < 1 or args.soak < 0:
        parser.error("need at least two trials, positive blocks/timeout and nonnegative soak")
    binaries = [("upstream", args.upstream.absolute()), ("alpaca", args.alpaca.absolute())]
    for _, binary in binaries:
        if not binary.is_file() or not os.access(binary, os.X_OK):
            parser.error(f"not executable: {binary}")
    if args.upstream.samefile(args.alpaca):
        parser.error("supply distinct executable files")
    with args.output.open("x") as out, tempfile.TemporaryDirectory() as temp:
        def emit(**row):
            print(json.dumps(row, sort_keys=True), file=out, flush=True)

        mem = memory_kib(Path("/proc/meminfo"))
        cpu = next((line.split(":", 1)[1].strip()
                    for line in Path("/proc/cpuinfo").read_text().splitlines()
                    if line.startswith("model name")), None)
        emit(event="environment", unix_ns=time.time_ns(), kernel=platform.release(), cpu=cpu,
             arch=platform.machine(), cpus=sorted(os.sched_getaffinity(0)), hz=TICKS,
             python=platform.python_version(), flags=FLAGS, trials=args.trials,
             blocks=args.blocks, soak_seconds=args.soak, timeout_seconds=args.timeout,
             graphics=args.graphics, software=os.getenv("LIBGL_ALWAYS_SOFTWARE"),
             session=os.getenv("XDG_SESSION_TYPE"), backend=os.getenv("GDK_BACKEND"),
             system_kib={k: mem[k] for k in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree")})
        for index in range(args.trials):
            order = reversed(binaries) if index % 2 else binaries
            for label, binary in order:
                home = Path(temp) / label
                home.mkdir(exist_ok=True)

                def report(event, **values):
                    emit(event=event, trial=index + 1, candidate=label, executable=binary.name,
                         fresh_home=index == 0, **values)

                try:
                    trial(args, binary, home, report)
                except Exception as error:
                    report("error", message=str(error))
                    raise
        # Avoid heating the executable page cache ahead of the first launch.
        for label, binary in binaries:
            digest = hashlib.sha256()
            with binary.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            emit(event="binary", candidate=label, executable=binary.name, sha256=digest.hexdigest())


if __name__ == "__main__":
    main()
