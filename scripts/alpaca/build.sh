#!/usr/bin/env bash
# Run from the Alpaca tree. All installable files stay in a private prefix.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
cd "$root"
pin=83fb95624b0439ee660c2679b43b38c8b63769cd
mode=${1:-app}
case "$mode" in
  baseline)
    source_dir=${2:?pass a clean Ghostty worktree}
    [[ $(git -C "$source_dir" rev-parse HEAD) == "$pin" ]]
    [[ -z $(git -C "$source_dir" status --porcelain) ]] || { echo 'Dirty baseline' >&2; exit 1; }
    ;;
  app|vt|check) source_dir=$root ;;
  *) echo "Usage: $0 {check|baseline PATH|app|vt}" >&2; exit 2 ;;
esac
prefix=$root/zig-out/$mode
[[ ! -L $root/zig-out && ! -L $prefix ]] || { echo 'Refusing linked prefix' >&2; exit 1; }
unset DESTDIR
cd "$source_dir"
jobs=$(python3 - "$mode" <<'PY'
import os, pathlib, shutil, sys
mem = {a: int(b) // 1024 for a,b,*_ in (line.split() for line in open('/proc/meminfo'))}
ram, swap = mem['MemAvailable:'], mem['SwapFree:']
cpus = len(os.sched_getaffinity(0))
base = pathlib.Path('/sys/fs/cgroup')
for line in open('/proc/self/cgroup'):
    if not line.startswith('0::'):
        continue
    path = base / line.strip()[3:].lstrip('/')
    for folder in (path, *path.parents):
        if not folder.is_relative_to(base):
            break
        for name in ('memory', 'memory.swap', 'cpu'):
            limit = folder / (name + '.max')
            if not limit.exists():
                continue
            value = limit.read_text().split()
            if value[0] == 'max':
                continue
            if name == 'cpu':
                cpus = min(cpus, max(1, int(value[0]) // int(value[1])))
            else:
                free = (int(value[0]) - int((folder / (name + '.current')).read_text())) // 2**20
                if name == 'memory':
                    ram = min(ram, free)
                else:
                    swap = min(swap, free)
disk = shutil.disk_usage('.').free // 2**20
jobs = 2 if ram >= 12288 and cpus >= 3 else 1
print(f'{ram} MiB available, {swap} MiB swap free, {disk} MiB disk free, {cpus} CPUs, -j{jobs}', file=sys.stderr)
# -j1 still permits large individual LLVM processes. Keep swap out of
# the RAM budget. The reference 8 GB N100 exhausted memory at -j1.
if sys.argv[1] != "check" and (ram < 9216 or disk < 6144):
    sys.exit('Insufficient headroom for this build. Retry after freeing resources.')
print(jobs)
PY
)
[[ $(zig version) == 0.17.0 ]] || { echo 'Use Zig 0.17.0' >&2; exit 1; }
exec 9>"$root/.alpaca-build.lock"
flock -n 9 || { echo 'A build is already running' >&2; exit 1; }
if [[ $mode == vt ]]; then
  # The upstream C test executable also runs the Zig VT suite (build.zig).
  # Build just one test binary and run it directly for per-test diagnostics.
  nice -n 10 zig build -j1 -Dcpu=baseline -Demit-lib-vt -Demit-test-exe \
    test-lib-vt-build --prefix "$prefix" --summary failures
  exec nice -n 10 "$prefix/bin/ghostty-vt-c-test"
fi
pkg-config --print-errors --exists 'gtk4 >= 4.18' 'libadwaita-1 >= 1.7' gtk4-layer-shell-0 \
  egl x11 wayland-client fontconfig freetype2 harfbuzz libpng zlib
for tool in msgfmt glib-compile-resources tic blueprint-compiler; do command -v "$tool"; done
dpkg --compare-versions "$(blueprint-compiler --version)" ge 0.20.0
[[ $mode != check ]] || exit 0
flags=(--release=fast -Dcpu=baseline -Dgtk-wayland=true -Dgtk-x11=true
       -fsys=freetype -fsys=harfbuzz -fsys=fontconfig -fsys=libpng -fsys=zlib)
nice -n 10 zig build "-j$jobs" "${flags[@]}" --prefix "$prefix" --summary failures
# Keep the historical executable for integrations and old registrations.
if [[ $mode == app && $(readlink "$prefix/bin/alpy" || true) != alpaca-terminal ]]; then
    ln -sT alpaca-terminal "$prefix/bin/alpy"
fi
