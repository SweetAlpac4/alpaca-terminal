#!/usr/bin/env python3
"""Measure the shipping scrollback action with a synthetic PTY in private Xvfb."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import socket
import subprocess
import sys
import tempfile
import threading
import time
import tty

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/alpaca"))
from benchmark import isolated_env, memory_kib, sample
from smoke import require_xvfb

ROW = ("\x1b[38;2;10;20;30mexport e\u0301 界 🙂 <&> " + "0123456789" * 9 + "\x1b[0m\r\n").encode()
BLOCK = ROW * 128
DSR = b"\x1b[6n"
KEY = re.compile(rb"\x07")
REPLY = re.compile(rb"\x1b\[\d+;\d+R")
FILE = re.compile(rb"/[^\x00-\x20\x7f\x1b]+/history\.txt")


def write_pty(data):
    remaining = memoryview(data)
    while remaining:
        remaining = remaining[os.write(1, remaining):]


def child(home, rows):
    tty.setraw(0)
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as control, selectors.DefaultSelector() as mux:
        control.bind(str(home / "control"))

        def event(name, **values):
            payload = dict(event=name, ns=time.monotonic_ns(), **values)
            control.sendto(json.dumps(payload).encode(), str(home / "record"))

        def load():
            event("load-start", bytes=len(BLOCK) * 160)
            for _ in range(160):
                write_pty(BLOCK)
            write_pty(DSR)

        for _ in range(rows // 128):
            write_pty(BLOCK)
        write_pty(ROW * (rows % 128))
        write_pty(DSR)
        pending = b""
        mux.register(0, selectors.EVENT_READ)
        mux.register(control, selectors.EVENT_READ)
        fence = "ready"
        worker = None
        while True:
            for item, _ in mux.select():
                if item.fileobj == control:
                    command = control.recv(64)
                    if command == b"stop":
                        if worker:
                            worker.join(5)
                            if worker.is_alive():
                                raise TimeoutError("PTY writer did not finish")
                        return
                    if command != b"load" or worker is not None or fence != "ready":
                        raise RuntimeError("invalid control command")
                    fence = "load-fence"
                    worker = threading.Thread(target=load, daemon=True)
                    worker.start()
                    continue
                chunk = os.read(0, 4096)
                if not chunk:
                    return
                pending += chunk
                for pattern, label in ((REPLY, fence), (FILE, "path"), (KEY, "key")):
                    match = pattern.search(pending)
                    if match:
                        fields = {}
                        if label == "ready":
                            fields = {"cols": os.get_terminal_size(1).columns,
                                      "rows": os.get_terminal_size(1).lines}
                        elif label == "path":
                            fields = {"path": os.fsdecode(match[0])}
                        event(label, **fields)
                        pending = pending[:match.start()] + pending[match.end():]
                if len(pending) > 4096:
                    raise RuntimeError("unexpected PTY reply length")


def sched_dispatches(pid):
    tasks = Path(f"/proc/{pid}/task")
    result = {}
    for task in tasks.iterdir():
        try:
            result[task.name] = int((task / "schedstat").read_text().split()[2])
        except FileNotFoundError:
            continue
    return result


def await_ready(record):
    record.settimeout(15)
    ready = json.loads(record.recv(4096))
    if ready["event"] != "ready":
        raise RuntimeError("PTY failed to initialize")
    return ready


def measure(proc, record, home, export, active, recovery):
    ready = await_ready(record)
    window = subprocess.check_output(["xdotool", "search", "--sync", "--onlyvisible", "--pid", str(proc.pid)],
                                     text=True, timeout=5).splitlines()[0]
    subprocess.run(["xdotool", "windowfocus", "--sync", window], check=True, timeout=5)
    focused = subprocess.check_output(["xdotool", "getwindowfocus", "getwindowpid"], timeout=5)
    if int(focused) != proc.pid:
        raise RuntimeError("wrong test window focused")
    time.sleep(1.5)
    before = sample(proc.pid)
    dispatch_before = sched_dispatches(proc.pid)
    events = {}
    if active:
        record.sendto(b"load", str(home / "control"))
        event = json.loads(record.recv(4096))
        if event["event"] != "load-start":
            raise RuntimeError("PTY load did not start")
        events["load-start"] = event

    observed = [before]
    first_byte = None
    buffer = home / "output"
    launch = time.monotonic_ns()
    keys = subprocess.Popen(["xdotool", "key", "--delay", "0", "ctrl+shift+y", "ctrl+g"])
    deadline = time.monotonic() + 10
    record.settimeout(.002)
    required = {"key"} | ({"path"} if export else set()) | ({"load-fence"} if active else set())
    try:
        while not required.issubset(events):
            if time.monotonic() > deadline or proc.poll() is not None:
                raise RuntimeError(f"test window stopped responding ({sorted(events)})")
            try:
                event = json.loads(record.recv(4096))
                events[event["event"]] = event
            except TimeoutError:
                pass
            if export and first_byte is None:
                if any(path.stat().st_size for path in buffer.glob("*/history.txt")):
                    first_byte = time.monotonic_ns()
            observed.append(sample(proc.pid))
    finally:
        if keys.wait(timeout=5) != 0:
            raise RuntimeError("test key injection failed")

    end = sample(proc.pid)
    dispatch_after = sched_dispatches(proc.pid)
    result = dict(geometry=[ready["cols"], ready["rows"]], active=active, export=export,
                  key_ns=events["key"]["ns"] - launch, before=before, after=end, samples=len(observed),
                  process_cpu_ticks=end["cpu_ticks"] - before["cpu_ticks"],
                  thread_dispatches=sum(dispatch_after[tid] - dispatch_before[tid]
                                        for tid in dispatch_after.keys() & dispatch_before.keys()),
                  peak_pss_kib=max(m["pss_kib"] for m in observed),
                  peak_uss_kib=max(m["uss_kib"] for m in observed))
    if active:
        load_ns = events["load-fence"]["ns"] - events["load-start"]["ns"]
        result.update(load_ns=load_ns, load_bytes=events["load-start"]["bytes"],
                      trigger_after_load_start_ns=launch - events["load-start"]["ns"])
    if export:
        path = Path(events["path"]["path"]).resolve(strict=True)
        if not path.is_relative_to(buffer) or path.name != "history.txt":
            raise RuntimeError("temporary export escaped the test profile")
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        result.update(export_ns=events["path"]["ns"] - launch,
                      first_byte_observed_ns=None if first_byte is None else first_byte - launch,
                      bytes=path.stat().st_size, sha256=digest)
        path.unlink()
    else:
        if any(buffer.iterdir()):
            raise RuntimeError("control unexpectedly exported a file")
    origin = events.get("path", events["key"])["ns"]
    result["recovery"] = {}
    for seconds in recovery:
        time.sleep(max(0, seconds - (time.monotonic_ns() - origin) / 1e9))
        result["recovery"][seconds] = sample(proc.pid)
    record.sendto(b"stop", str(home / "control"))
    if proc.wait(timeout=10) != 0:
        raise RuntimeError("terminal exit failed")
    return result


def trial(binary, rows, export, active, compressed, recovery):
    with tempfile.TemporaryDirectory(prefix="alpaca-export-") as folder, socket.socket(
        socket.AF_UNIX, socket.SOCK_DGRAM
    ) as record:
        home = Path(folder)
        buffer = home / "output"
        buffer.mkdir()
        record.bind(str(home / "record"))
        env = isolated_env(home)
        env["TMPDIR"] = str(buffer)
        runtime = home / "runtime"
        runtime.mkdir(mode=0o700)
        env["XDG_RUNTIME_DIR"] = str(runtime)
        action = "write_scrollback_file:paste,vt" if export else "ignore"
        config = home / "settings"
        config.write_text(f"keybind = ctrl+shift+y={action}\n"
                          f"scrollback-compression = {str(compressed).lower()}\n"
                          "scrollback-limit-bytes = 50000000\n")
        args = [binary, f"--config-file={config}", "--gtk-single-instance=false",
                "--linux-cgroup=never", "--shell-integration=none", "--window-width=80",
                "--window-height=24", "-e", sys.executable, "-I", Path(__file__).resolve(),
                "--child", home, str(rows)]
        with subprocess.Popen(args, env=env, cwd=home, stdin=subprocess.DEVNULL) as proc:
            try:
                return measure(proc, record, home, export, active, recovery)
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()


def main():
    if sys.argv[1:2] == ["--child"]:
        child(Path(sys.argv[2]), int(sys.argv[3]))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--rows", type=int, default=90_000)
    parser.add_argument("--pairs", type=int, default=4)
    parser.add_argument("--active", action="store_true")
    parser.add_argument("--compressed", action="store_true")
    parser.add_argument("--recovery", nargs="+", type=int, default=[1, 5, 15, 30, 60])
    args = parser.parse_args()
    if args.rows < 32 or args.rows > 160_000 or args.pairs < 1:
        parser.error("choose 32 to 160000 rows and at least one pair")
    require_xvfb()
    with args.output.open("x") as out, args.binary.open("rb") as binary:
        print(json.dumps(dict(binary_sha256=hashlib.file_digest(binary, "sha256").hexdigest(),
                              rows=args.rows, compression_enabled=args.compressed,
                              cpu_tick_rate=os.sysconf("SC_CLK_TCK"), backend="xvfb")), file=out, flush=True)
        for index in range(args.pairs):
            for export in ((False, True) if index % 2 == 0 else (True, False)):
                ram = memory_kib(Path("/proc/meminfo"))["MemAvailable"]
                if ram < 2 * 1024**2:
                    raise RuntimeError("RAM headroom below 2 GiB")
                result = trial(args.binary.resolve(), args.rows, export, args.active,
                               args.compressed, sorted(set(args.recovery)))
                print(json.dumps(dict(pair=index + 1, available_kib=ram, **result)), file=out, flush=True)


if __name__ == "__main__":
    main()
