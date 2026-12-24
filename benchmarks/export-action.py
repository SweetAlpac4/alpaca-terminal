#!/usr/bin/env python3
"""Measure the shipping scrollback action with a synthetic PTY in private Xvfb."""
import argparse
from contextlib import ExitStack
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import selectors
import socket
import signal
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
FILE = re.compile(rb"/[^\x00-\x20\x7f\x1b]+/(?:history|screen|selection)\.(?:txt|html)")
TRACE = re.compile(rb"scrollback_export\): mode=(\w+) lock_ns=(\d+)")


@dataclass(frozen=True)
class Case:
    scope: str = "scrollback"
    emit: str = "vt"
    repeat: int = 1
    resize: bool = False
    limit_lines: int | None = None
    active_kind: str = "append"
    failure: str | None = None
    alternate: bool = False
    app_cpus: str | None = None
    export_root: str | None = None
    queue_close: bool = False

    @property
    def filename(self):
        stem = "history" if self.scope == "scrollback" else self.scope
        return f"{stem}.{'html' if self.emit == 'html' else 'txt'}"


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

        def load(block):
            event("load-start", bytes=len(block) * 160)
            for _ in range(160):
                write_pty(block)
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
                    if command in (b"fence", b"alternate"):
                        fence = "geometry"
                        if command == b"alternate":
                            write_pty(b"\x1b[?1049h")
                        write_pty(DSR)
                        continue
                    if command not in (b"load", b"overwrite") or worker is not None:
                        raise RuntimeError("invalid control command")
                    fence = "load-fence"
                    # Visible-grid updates exercise concurrent parsing without
                    # changing the history captured by the export.
                    block = BLOCK if command == b"load" else b"\x1b[1;1Hactive" * 1024
                    worker = threading.Thread(target=load, args=(block,), daemon=True)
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
                        if label in ("ready", "geometry"):
                            fields = {"cols": os.get_terminal_size(1).columns,
                                      "rows": os.get_terminal_size(1).lines, "child": os.getpid()}
                        elif label == "path":
                            fields = {"path": os.fsdecode(match[0])}
                        event(label, **fields)
                        pending = pending[:match.start()] + pending[match.end():]
                if len(pending) > 4096:
                    raise RuntimeError("unexpected PTY reply length")


def scheduler_sample(pid):
    """Main thread runtime in ns and dispatch counts for all surviving threads."""
    tasks = Path(f"/proc/{pid}/task")
    dispatches = {}
    main_cpu_ns = None
    for task in tasks.iterdir():
        try:
            runtime, _, count = (task / "schedstat").read_text().split()[:3]
            dispatches[task.name] = int(count)
            if task.name == str(pid):
                main_cpu_ns = int(runtime)
        except FileNotFoundError:
            continue
    if main_cpu_ns is None:
        raise RuntimeError("missing GTK main thread in scheduler sample")
    return main_cpu_ns, dispatches


def await_ready(record):
    record.settimeout(15)
    ready = json.loads(record.recv(4096))
    if ready["event"] != "ready":
        raise RuntimeError("PTY failed to initialize")
    return ready


def measure(proc, record, home, buffer, export, active, recovery, case, ready):
    before = sample(proc.pid)
    main_before, dispatch_before = scheduler_sample(proc.pid)
    events = {}
    if active:
        record.sendto(b"load" if case.active_kind == "append" else b"overwrite", str(home / "control"))
        event = json.loads(record.recv(4096))
        if event["event"] != "load-start":
            raise RuntimeError("PTY load did not start")
        events["load-start"] = event

    observed = [before]
    first_byte = None
    launch = time.monotonic_ns()
    keys = subprocess.Popen(
        ["wtype", "-M", "ctrl", "-M", "shift", "-s", "80", "-k", "y",
         "-s", "80", "-m", "shift", "-k", "g"]
        if wayland() else ["xdotool", "key", "--delay", "0", "ctrl+shift+y", "ctrl+g"]
    )
    deadline = time.monotonic() + 10
    record.settimeout(.002)
    publishes = export and case.failure is None and not case.alternate
    required = {"key"} | ({"path"} if publishes else set()) | ({"load-fence"} if active else set())
    try:
        while not required.issubset(events):
            if time.monotonic() > deadline or proc.poll() is not None:
                raise RuntimeError(f"test window stopped responding ({sorted(events)})")
            try:
                event = json.loads(record.recv(4096))
                events[event["event"]] = event
            except TimeoutError:
                pass
            if publishes and first_byte is None:
                if any(path.stat().st_size for path in buffer.glob(f"*/{case.filename}")):
                    first_byte = time.monotonic_ns()
            observed.append(sample(proc.pid))
    finally:
        if keys.wait(timeout=5) != 0:
            raise RuntimeError("test key injection failed")

    end = sample(proc.pid)
    main_after, dispatch_after = scheduler_sample(proc.pid)
    result = dict(geometry=[ready["cols"], ready["rows"]], active=active, export=export,
                  key_ns=events["key"]["ns"] - launch, before=before, after=end, samples=len(observed),
                  main_cpu_ns=main_after - main_before,
                  process_cpu_ticks=end["cpu_ticks"] - before["cpu_ticks"],
                  thread_dispatches=sum(dispatch_after[tid] - dispatch_before[tid]
                                        for tid in dispatch_after.keys() & dispatch_before.keys()),
                  peak_pss_kib=max(m["pss_kib"] for m in observed),
                  peak_uss_kib=max(m["uss_kib"] for m in observed))
    if active:
        load_ns = events["load-fence"]["ns"] - events["load-start"]["ns"]
        result.update(load_ns=load_ns, load_bytes=events["load-start"]["bytes"],
                      trigger_after_load_start_ns=launch - events["load-start"]["ns"])
    if publishes:
        path = Path(events["path"]["path"]).resolve(strict=True)
        if path.parent.parent != buffer or path.name != case.filename or path.stat().st_mode & 0o777 != 0o600:
            raise RuntimeError("temporary export escaped the test profile")
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        result.update(export_ns=events["path"]["ns"] - launch,
                      first_byte_observed_ns=None if first_byte is None else first_byte - launch,
                      bytes=path.stat().st_size, sha256=digest)
        path.unlink()
        path.parent.rmdir()
    elif "path" in events or any(buffer.iterdir()):
        raise RuntimeError("action unexpectedly exported a file or left partial data")
    origin = events.get("path", events["key"])["ns"]
    result["recovery"] = {}
    for seconds in recovery:
        time.sleep(max(0, seconds - (time.monotonic_ns() - origin) / 1e9))
        result["recovery"][seconds] = sample(proc.pid)
    return result


def queue_close(proc, buffer, filename, ready):
    subprocess.run(["xdotool", "key", "ctrl+shift+y"], check=True, timeout=5)
    until = time.monotonic() + 5
    while time.monotonic() < until:
        path = next(iter(buffer.glob(f"*/{filename}")), None)
        if path and (written := path.stat().st_size):
            break
        time.sleep(.005)
    else:
        raise RuntimeError("no partial export before the close request")
    requested = time.monotonic_ns()
    subprocess.run(["xdotool", "key", "ctrl+shift+w"], check=True, timeout=5)
    if proc.wait(timeout=10) != 0:
        raise RuntimeError("queued close did not exit cleanly")
    elapsed = time.monotonic_ns() - requested
    size = path.stat().st_size
    if size <= written:
        raise RuntimeError("export did not grow after the close request")
    with path.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    return dict(close_wait_ns=elapsed, bytes_at_close=written, bytes=size,
                sha256=digest, geometry=[ready["cols"], ready["rows"]])


def trial(binary, rows, export, active, compressed, recovery, case=Case(), probe=None):
    with ExitStack() as cleanup:
        home = Path(cleanup.enter_context(tempfile.TemporaryDirectory(prefix="alpaca-export-")))
        record = cleanup.enter_context(socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM))
        if case.export_root:
            buffer = Path(cleanup.enter_context(tempfile.TemporaryDirectory(
                prefix="output-", dir=case.export_root)))
        else:
            buffer = home / "output"
            buffer.mkdir()
        record.bind(str(home / "record"))
        env = isolated_env(home)
        env["TMPDIR"] = str(buffer)
        runtime = home / "runtime"
        runtime.mkdir(mode=0o700)
        env["XDG_RUNTIME_DIR"] = str(runtime)
        if wayland():
            env["WAYLAND_DISPLAY"] = str(Path(os.environ["XDG_RUNTIME_DIR"]) / os.environ["WAYLAND_DISPLAY"])
        if probe:
            env["ALPACA_EXPORT_PROBE"] = probe
            env["GHOSTTY_LOG"] = "1"
        action = f"write_{case.scope}_file:paste,{case.emit}" if export else "ignore"
        config = home / "settings"
        config.write_text(f"keybind = ctrl+shift+y={action}\n"
                          "keybind = ctrl+shift+a=select_all\n"
                          f"scrollback-compression = {str(compressed).lower()}\n"
                          "scrollback-limit-bytes = 50000000\n"
                          + ("keybind = ctrl+shift+w=quit\nconfirm-close-surface=false\n"
                             if case.queue_close else "")
                          + (f"scrollback-limit-lines = {case.limit_lines}\n" if case.limit_lines else ""))
        args = [binary, f"--config-file={config}", "--gtk-single-instance=false",
                "--linux-cgroup=never", "--shell-integration=none", "--window-width=80",
                "--window-height=24", "-e", sys.executable, "-I", Path(__file__).resolve(),
                "--child", home, str(rows)]
        if case.app_cpus:
            args = ["taskset", "-c", case.app_cpus, *args]
        with subprocess.Popen(args, env=env, cwd=home, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE,
                              restore_signals=False, preexec_fn=ignore_xfsz if case.failure == "writer" else None) as proc:
            # Drain logs separately so tracing and a file-size limit do not
            # block the GTK main thread. Retain them only in the test process.
            diagnostics = []
            drain = threading.Thread(target=lambda: diagnostics.extend(proc.stderr), daemon=True)
            drain.start()
            try:
                ready = await_ready(record)
                window = focus(proc.pid)
                original = [ready["cols"], ready["rows"]]
                if case.resize:
                    subprocess.run(["xdotool", "windowsize", "--sync", window, "525", "370"], check=True, timeout=5)
                    until = time.monotonic() + 5
                    while [ready["cols"], ready["rows"]] == original:
                        if time.monotonic() >= until:
                            raise TimeoutError("GTK resize did not reach the PTY")
                        record.sendto(b"fence", str(home / "control"))
                        ready = json.loads(record.recv(4096))
                        if ready["event"] != "geometry":
                            raise RuntimeError("missing PTY geometry after resize")
                        time.sleep(.05)
                if case.failure == "writer":
                    _, hard = resource.prlimit(proc.pid, resource.RLIMIT_FSIZE)
                    resource.prlimit(proc.pid, resource.RLIMIT_FSIZE, (4096, hard))
                if case.alternate:
                    record.sendto(b"alternate", str(home / "control"))
                    ready = json.loads(record.recv(4096))
                    if ready["event"] != "geometry":
                        raise RuntimeError("alternate-screen parser fence missing")
                time.sleep(1.5)
                results = []
                for index in range(case.repeat):
                    if case.scope == "selection":
                        select = ["wtype", "-M", "ctrl", "-M", "shift", "-k", "a"] if wayland() else [
                            "xdotool", "key", "ctrl+shift+a"]
                        subprocess.run(select, check=True, timeout=5)
                    result = (queue_close(proc, buffer, case.filename, ready) if case.queue_close else
                              measure(proc, record, home, buffer, export, active, recovery, case, ready))
                    results.append(dict(result, cycle=index + 1, original_geometry=original))
                    if case.app_cpus and not case.queue_close:
                        results[-1]["app_affinity"] = sorted(os.sched_getaffinity(proc.pid))
                if not case.queue_close:
                    record.sendto(b"stop", str(home / "control"))
                if proc.wait(timeout=10) != 0 or Path(f"/proc/{ready['child']}").exists():
                    raise RuntimeError("terminal or synthetic child did not exit cleanly")
                drain.join(5)
                log = b"".join(diagnostics)
                traces = TRACE.findall(log)
                if probe and (len(traces) != case.repeat or any(mode.decode() != probe for mode, _ in traces)):
                    raise RuntimeError(f"missing native lock samples: {log[-3000:]!r}")
                if case.failure:
                    error = b"OutOfMemory" if case.failure == "oom" else b"WriteFailed"
                    if error not in log:
                        raise RuntimeError(f"expected {error!r}: {log[-3000:]!r}")
                for result, (_, ns) in zip(results, traces):
                    result["lock_ns"] = int(ns)
                return results
            except Exception:
                for line in diagnostics[-12:]:
                    sys.stderr.buffer.write(line)
                raise
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()


def ignore_xfsz():
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)


def wayland():
    return os.environ.get("GDK_BACKEND") == "wayland"


def focus(pid):
    if wayland():
        def focused(node):
            if node.get("focused") and node.get("pid") == pid:
                return True
            return any(focused(child) for child in node["nodes"] + node["floating_nodes"])

        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            tree = json.loads(subprocess.check_output(["swaymsg", "-t", "get_tree"], timeout=5))
            if focused(tree):
                return None
            time.sleep(.05)
        raise RuntimeError("wrong test Wayland window focused")
    window = subprocess.check_output(["xdotool", "search", "--sync", "--onlyvisible", "--pid", str(pid)],
                                     text=True, timeout=5).splitlines()[0]
    subprocess.run(["xdotool", "windowfocus", "--sync", window], check=True, timeout=5)
    focused = subprocess.check_output(["xdotool", "getwindowfocus", "getwindowpid"], timeout=5)
    if int(focused) != pid:
        raise RuntimeError("wrong test window focused")
    return window


def host_sample():
    cpu = Path("/sys/devices/system/cpu")
    zones = Path("/sys/class/thermal").glob("thermal_zone*")
    package = next((z / "temp" for z in zones
                    if (z / "type").read_text().strip() == "x86_pkg_temp"), None)
    return {
        "ns": time.monotonic_ns(),
        "affinity": sorted(os.sched_getaffinity(0)),
        "package_millicelsius": int(package.read_text()) if package else None,
        "cpufreq_khz": {p.parts[-3]: int(p.read_text())
                        for p in sorted(cpu.glob("cpu[0-9]*/cpufreq/scaling_cur_freq"))},
        "cpu_ticks": {fields[0]: [int(v) for v in fields[1:]]
                      for line in Path("/proc/stat").read_text().splitlines()
                      if (fields := line.split())[0].startswith("cpu")},
        "cpu_psi": Path("/proc/pressure/cpu").read_text().splitlines(),
        "io_psi": Path("/proc/pressure/io").read_text().splitlines(),
    }


def main():
    if sys.argv[1:2] == ["--child"]:
        child(Path(sys.argv[2]), int(sys.argv[3]))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--probe", choices=["live", "preserved", "oom"])
    parser.add_argument("--reference-probe", choices=["live", "preserved"])
    parser.add_argument("--rows", type=int, default=90_000)
    parser.add_argument("--pairs", type=int, default=4)
    parser.add_argument("--pair-offset", type=int, default=0)
    parser.add_argument("--active", action="store_true")
    parser.add_argument("--compressed", action="store_true")
    parser.add_argument("--recovery", nargs="+", type=int, default=[1, 5, 15, 30, 60])
    parser.add_argument("--scope", choices=["scrollback", "screen", "selection"], default="scrollback")
    parser.add_argument("--emit", choices=["plain", "vt", "html"], default="vt")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--resize", action="store_true")
    parser.add_argument("--limit-lines", type=int)
    parser.add_argument("--active-kind", choices=["append", "overwrite"], default="append")
    parser.add_argument("--failure", choices=["oom", "writer", "io", "canceled"])
    parser.add_argument("--alternate", action="store_true")
    parser.add_argument("--app-cpus")
    parser.add_argument("--host-samples", action="store_true")
    parser.add_argument("--export-root", type=Path)
    parser.add_argument("--queue-close", action="store_true")
    args = parser.parse_args()
    if args.rows < 32 or args.rows > 160_000 or args.pairs < 1 or args.pair_offset < 0:
        parser.error("choose 32 to 160000 rows and at least one pair")
    if args.repeat < 1 or (args.active and args.repeat != 1):
        parser.error("active trials require one export per launch")
    if args.reference_probe and not args.candidate:
        parser.error("--reference-probe requires --candidate")
    if args.failure and (args.candidate or args.active or args.repeat != 1):
        parser.error("failure trials use one binary and one idle export per launch")
    if args.failure == "oom" and (args.probe != "oom" or not args.compressed):
        parser.error("OOM probes require --probe oom and compressed history")
    if args.failure in ("io", "canceled") and not args.export_root:
        parser.error("filesystem errors require a fault-injecting export filesystem")
    if args.queue_close and (wayland() or not args.export_root or not args.candidate or
                             args.repeat != 1 or args.active or args.failure or args.alternate or
                             args.scope != "scrollback"):
        parser.error("queued close checks one idle history export per Xvfb launch on a slow mount")
    if args.alternate and (args.scope != "scrollback" or args.active or args.failure):
        parser.error("the alternate-screen probe checks the idle history action")
    if wayland():
        from native import private as require_private_sway

        if args.resize:
            parser.error("the forced resize fixture uses Xvfb")
        require_private_sway()
    else:
        require_xvfb()
    case = Case(args.scope, args.emit, args.repeat, args.resize, args.limit_lines,
                args.active_kind, args.failure, args.alternate, args.app_cpus,
                str(args.export_root.resolve(strict=True)) if args.export_root else None,
                args.queue_close)
    baseline = args.binary.resolve(strict=True)
    if args.candidate:
        variants = [("baseline", baseline, True, args.reference_probe),
                    ("candidate", args.candidate.resolve(strict=True), True, args.probe)]
    elif args.failure:
        variants = [("failure", baseline, True, args.probe)]
    else:
        variants = [("control", baseline, False, None), ("export", baseline, True, args.probe)]
    digests = {}
    for name, binary, _, _ in variants:
        with binary.open("rb") as file:
            digests[name] = hashlib.file_digest(file, "sha256").hexdigest()
    parity_required = args.candidate and not case.alternate and (
        not args.active or (case.active_kind == "overwrite" and case.scope == "scrollback")
    )
    expected = None
    with args.output.open("x") as out:
        print(json.dumps(dict(binary_sha256=digests[variants[0][0]], binaries=digests, case=asdict(case),
                              rows=args.rows, compression_enabled=args.compressed,
                              cpu_tick_rate=os.sysconf("SC_CLK_TCK"),
                              backend="wayland" if wayland() else "xvfb")), file=out, flush=True)
        for index in range(args.pair_offset, args.pair_offset + args.pairs):
            for name, binary, export, probe in variants if index % 2 == 0 else reversed(variants):
                ram = memory_kib(Path("/proc/meminfo"))["MemAvailable"]
                if ram < 2 * 1024**2:
                    raise RuntimeError("RAM headroom below 2 GiB")
                host_before = host_sample() if args.host_samples else None
                if host_before and (host_before["package_millicelsius"] or 0) >= 85000:
                    raise RuntimeError("CPU package reached the 85 C trial limit")
                results = trial(binary, args.rows, export, args.active, args.compressed,
                                sorted(set(args.recovery)), case, probe)
                host_after = host_sample() if args.host_samples else None
                for result in results:
                    if host_before:
                        result.update(host_before=host_before, host_after=host_after)
                    print(json.dumps(dict(pair=index + 1, variant=name, probe=probe,
                                          available_kib=ram, **result)), file=out, flush=True)
                    if parity_required:
                        current = result["geometry"], result["bytes"], result["sha256"]
                        if expected is None:
                            expected = current
                        elif current != expected:
                            raise RuntimeError(f"export mismatch in {name}/{index + 1}: {current} vs {expected}")


if __name__ == "__main__":
    main()
