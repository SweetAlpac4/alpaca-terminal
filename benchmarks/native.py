"""Run under headless.sh. Exercise Kitty pixels and repeated PTY lifetimes."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/alpaca"))
from benchmark import FLAGS, isolated_env, memory_kib, sample
from smoke import count_spans
from surfaces import live_children
import surfaces


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def private():
    pid = int(os.environ["TEST_SWAY_PID"])
    proc = Path("/proc", str(pid))
    check((proc / "exe").resolve().name == "sway" and
          b"WLR_BACKENDS=headless" in (proc / "environ").read_bytes().split(b"\0"),
          "requires private headless Sway")
    for name in ("WAYLAND_DISPLAY", "SWAYSOCK"):
        path = Path(os.environ["XDG_RUNTIME_DIR"]) / os.environ[name]
        with socket.socket(socket.AF_UNIX) as sock:
            sock.connect(str(path))
            peer = struct.unpack("3i", sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            check(peer[:2] == (pid, os.getuid()), "unexpected compositor peer")


def run(*cmd):
    private()
    return subprocess.check_output(cmd, timeout=5)


def resources(pid):
    proc = Path("/proc", str(pid))
    clients = {}
    for entry in (proc / "fdinfo").iterdir():
        try:
            data = dict(line.split(":\t", 1) for line in entry.read_text().splitlines()
                        if line.startswith("drm-") and ":\t" in line)
        except FileNotFoundError:
            continue
        if data.get("drm-driver") == "i915":
            clients[data["drm-client-id"]] = data
    check(clients, "missing i915 client")
    mem = memory_kib(Path("/proc/meminfo"))
    check(mem["MemAvailable"] > 2 * 1024**2, "insufficient RAM")
    return dict(**sample(pid), anon_pss_kib=memory_kib(proc / "smaps_rollup")["Pss_Anon"],
                available_kib=mem["MemAvailable"], swap_free_kib=mem["SwapFree"],
                i915=[{k: d[k] for k in ("drm-engine-render", "drm-resident-system0",
                                         "drm-shared-system0")} for d in clients.values()])


def wait_for(proc, test):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and proc.poll() is None:
        value = test()
        if value:
            return value
        time.sleep(.08)
    raise RuntimeError(f"condition failed, exit={proc.poll()}")


def frame():
    header, rgb = run("grim", "-t", "ppm", "-").split(b"\n255\n", 1)
    check(header.startswith(b"P6\n") and len(rgb) == 1280 * 800 * 3, "unexpected frame")
    return rgb


def graphics(proc, home, emit, repeats=1, image_size=24):
    def color(expected, smaller_than=None):
        def match():
            rgb = frame()
            counts = [count_spans(rgb, bytes.fromhex(c)) for c in ("ff0000", "00ff00")]
            if ([n > 100 for n in counts] == expected and
                    all(n == 0 or n > 100 for n in counts) and
                    (smaller_than is None or sum(counts) < smaller_than)):
                return counts
        return wait_for(proc, match)

    def image(action, rgb, width=image_size):
        payload = base64.b64encode(rgb * width * image_size)
        control = b"a=" + action + f",q=2,i=7,f=24,s={width},v={image_size},".encode()
        packets = [b"\033[H"]
        for start in range(0, len(payload), 4096):
            end = start + 4096
            more = b"1" if end < len(payload) else b"0"
            packets.extend((b"\033_G", control, b"m=", more, b";", payload[start:end], b"\033\\"))
            control = b"a=f,q=2," if action.startswith(b"f") else b"q=2,"
        return b"".join(packets)

    wait_for(proc, (home / "ready").exists)
    time.sleep(.5)
    rgb = frame()
    center = (400 * 1280 + 640) * 3
    shade = rgb[center:center + 3]
    check(len(set(shade)) == 1 and 120 <= shade[0] <= 135, f"opacity {shade.hex()}")
    emit("opacity", center=shade.hex(), **resources(proc.pid))
    red, green = [True, False], [False, True]
    with (home / "fifo").open("r+b", buffering=0) as out:
        for index in range(1, repeats + 1):
            out.write(image(b"T,c=12,r=6", b"\xff\0\0"))
            emit("red", repeat=index, spans=color(red))
            out.write(image(b"T,c=12,r=6", b"\0\xff\0"))
            emit("replace", repeat=index, spans=color(green))
            out.write(image(b"f,z=250", b"\xff\0\0") + b"\033_Ga=a,i=7,q=2,r=1,z=250,s=3;\033\\")
            emit("animate", repeat=index, frames=[color(x) for x in (red, green, red)],
                 **resources(proc.pid))
            if repeats > 1:
                # Replace the animation with a differently sized static
                # image at the top, then scroll two placement rows away.
                out.write(image(b"T,c=12,r=6", b"\0\xff\0", width=image_size // 2))
                before = color(green)
                out.write(b"\033[2S")
                emit("scroll", repeat=index, before=before,
                     after=color(green, smaller_than=sum(before)))
            out.write(b"\033_Ga=d,d=I,i=7,q=2;\033\\")
            emit("delete", repeat=index, spans=color([False, False]))
            time.sleep(1)
            emit("settled", repeat=index, **resources(proc.pid))
    status = proc.wait(timeout=10)
    check(status == 0, "graphics child exit")
    emit("graphics_exit", status=status)


def cycles(proc, home, emit, count):
    def press(key):
        if os.environ["GDK_BACKEND"] == "x11":
            # Only the compositor's own Xwayland display and our focused client.
            display = (Path(os.environ["XDG_RUNTIME_DIR"]) / "displays").read_text().splitlines()[2]
            check(display == os.environ["DISPLAY"], "Xwayland display mismatch")
            focused = run("xdotool", "getwindowfocus", "getwindowpid")
            check(int(focused) == proc.pid, "unexpected X11 focus")
            run("xdotool", "key", "ctrl+shift+x" if key == "pane" else "ctrl+shift+" + key)
        else:
            modifiers = [] if key == "pane" else ["-M", "ctrl", "-M", "shift"]
            run("wtype", "-s", "120", *modifiers, "-k", "F8" if key == "pane" else key, "-s", "80")

    def step(key, n):
        if key:
            press(key)
        wait_for(proc, lambda: len(live_children(home)) == n)
        time.sleep(1 if n == 3 and os.environ["GDK_BACKEND"] == "x11" else .45)
        children = live_children(home)
        check(len({c["tty"] for c in children.values()}) == n, "PTY count")
        return children

    first = step(None, 1)
    emit("initial", children=first, **resources(proc.pid))
    seen = set(first)
    for i in range(1, count + 1):
        tabs = step("t", 2)
        second, = tabs.keys() - first.keys()
        split = step("o", 3)
        third, = split.keys() - tabs.keys()
        width = tabs[second]["cols"]
        check(max(split[k]["cols"] for k in (second, third)) < width, "split width")
        emit("split", cycle=i, children=split, **resources(proc.pid))
        seen.update(split)
        restored = step("pane", 2)
        check(restored.keys() == tabs.keys() and restored[second]["cols"] == width, "restore")
        check(step("w", 1).keys() == first.keys(), "lost first PTY")
        emit("closed", cycle=i, **resources(proc.pid))
    time.sleep(10)
    emit("recovery", **resources(proc.pid))
    press("w")
    check(proc.wait(timeout=10) == 0 and not live_children(home), "terminal teardown")
    hangups = {int(p.stem) for p in home.glob("*.hup")}
    check(seen == hangups and len(seen) == 2 * count + 1, "missing hangups")
    emit("exit", hangups=sorted(hangups))


def trial(binary, home, emit, count, graphics_repeats, image_size):
    env = isolated_env(home)
    env.update(SHELL="/bin/sh")
    modes = ("graphics", "cycles") if count else ("graphics",)
    for mode in modes:
        if mode == "graphics":
            os.mkfifo(home / "fifo")
            args = ["--background=000000", "--background-opacity=0.5",
                    "-e", "/bin/sh", "-c", "touch ready; cat fifo"]
        else:
            cmd = f"direct:{sys.executable} -B -E -s -S {surfaces.__file__} --child"
            close = "ctrl+shift+x" if os.environ["GDK_BACKEND"] == "x11" else "f8"
            args = ["--confirm-close-surface=false", f"--keybind={close}=close_surface",
                    f"--command={cmd}"]
        proc = subprocess.Popen([binary, *FLAGS, "--shell-integration=none", *args],
                                env=env, cwd=home, stdin=subprocess.DEVNULL)
        try:
            if mode == "graphics":
                graphics(proc, home, emit, graphics_repeats, image_size)
            else:
                cycles(proc, home, emit, count)
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=8)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binaries", nargs=2, type=Path)
    parser.add_argument("--cycles", type=int, default=10, help="tab/split cycles, 0 for graphics only")
    parser.add_argument("--graphics-repeats", type=int, default=1)
    parser.add_argument("--image-size", type=int, choices=(24, 256), default=24)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.cycles < 0 or args.graphics_repeats < 1 or args.binaries[0].samefile(args.binaries[1]):
        parser.error("supply distinct binaries, nonnegative cycles and positive graphics repeats")
    private()
    candidates = list(zip(("reference", "candidate"), args.binaries))
    hashes = {}
    for label, binary in candidates:
        with binary.open("rb") as stream:
            hashes[label] = hashlib.file_digest(stream, "sha256").hexdigest()
    with args.output.open("x") as log:
        for index, pair in enumerate((candidates, reversed(candidates)), 1):
            for label, binary in pair:
                def emit(event, **data):
                    print(json.dumps(dict(backend=os.environ["GDK_BACKEND"], trial=index,
                                          binary=binary.name, label=label, event=event, **data)),
                          file=log, flush=True)
                emit("binary", sha256=hashes[label], image_size=args.image_size)
                with tempfile.TemporaryDirectory() as tmp:
                    trial(binary.absolute(), Path(tmp), emit, args.cycles, args.graphics_repeats,
                          args.image_size)
