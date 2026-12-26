"""Run under headless.sh. Exercise Kitty pixels and repeated PTY lifetimes."""
import argparse
import base64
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


def wait_for(proc, test, description="condition"):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and proc.poll() is None:
        value = test()
        if value:
            return value
        time.sleep(.08)
    raise RuntimeError(f"{description} failed, exit={proc.poll()}")


def frame():
    header, rgb = run("grim", "-t", "ppm", "-").split(b"\n255\n", 1)
    check(header.startswith(b"P6\n") and len(rgb) == 1280 * 800 * 3, "unexpected frame")
    return rgb


def opacity_sample(proc):
    # headless.sh uses a white desktop. The shell can signal readiness
    # before the compositor has presented the first terminal frame.
    def visible_center():
        center = (400 * 1280 + 640) * 3
        shade = frame()[center:center + 3]
        if shade != b"\xff\xff\xff":
            return shade

    shade = wait_for(proc, visible_center, "opacity (waiting for non-white center)")
    check(len(set(shade)) == 1 and 120 <= shade[0] <= 135, f"opacity {shade.hex()}")
    return shade.hex()


def graphics(proc, home, emit):
    def color(expected):
        def match():
            rgb = frame()
            counts = [count_spans(rgb, bytes.fromhex(c)) for c in ("ff0000", "00ff00")]
            if [n > 100 for n in counts] == expected and all(n == 0 or n > 100 for n in counts):
                return counts
        return wait_for(proc, match)

    def image(action, rgb):
        return (b"\033[H\033_Ga=" + action + b",q=2,i=7,f=24,s=24,v=24;" +
                base64.b64encode(rgb * 576) + b"\033\\")

    wait_for(proc, (home / "ready").exists)
    time.sleep(.5)
    emit("opacity", center=opacity_sample(proc), **resources(proc.pid))
    red, green = [True, False], [False, True]
    with (home / "fifo").open("r+b", buffering=0) as out:
        out.write(image(b"T,c=12,r=6", b"\xff\0\0"))
        emit("red", spans=color(red))
        out.write(image(b"T,c=12,r=6", b"\0\xff\0"))
        emit("replace", spans=color(green))
        out.write(image(b"f,z=250", b"\xff\0\0") + b"\033_Ga=a,i=7,q=2,r=1,z=250,s=3;\033\\")
        emit("animate", frames=[color(x) for x in (red, green, red)], **resources(proc.pid))
        out.write(b"\033_Ga=d,d=I,i=7,q=2;\033\\")
        emit("delete", spans=color([False, False]))
        time.sleep(1)
        emit("settled", **resources(proc.pid))
    check(proc.wait(timeout=10) == 0, "graphics child exit")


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


def trial(binary, home, emit, count):
    env = isolated_env(home)
    env.update(SHELL="/bin/sh")
    for mode in ("graphics", "cycles"):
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
                graphics(proc, home, emit)
            else:
                cycles(proc, home, emit, count)
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=8)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binaries", nargs=2, type=Path)
    parser.add_argument("--cycles", type=int, default=10)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.cycles < 1 or args.binaries[0].samefile(args.binaries[1]):
        parser.error("supply distinct binaries and a positive cycle count")
    private()
    with args.output.open("x") as log:
        for index, pair in enumerate((args.binaries, reversed(args.binaries)), 1):
            for binary in pair:
                def emit(event, **data):
                    print(json.dumps(dict(backend=os.environ["GDK_BACKEND"], trial=index,
                                          binary=binary.name, event=event, **data)), file=log, flush=True)
                with tempfile.TemporaryDirectory() as tmp:
                    trial(binary.absolute(), Path(tmp), emit, args.cycles)
