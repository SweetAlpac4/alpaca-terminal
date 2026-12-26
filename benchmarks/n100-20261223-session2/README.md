# N100 session 2 evidence

The bash commands below use absolute paths to the pinned Ghostty executable
(`ghost`), develop `1c5641488b17acd20cd072a466a99230b0ebcbc0` (`base`)
and the isolated cursor build (`app`). The recorded binary hashes are in
the JSONL headers. The archived cursor build and its provenance are listed
in [cursor-artifacts.sha256](cursor-artifacts.sha256) and
[cursor-build-provenance.txt](cursor-build-provenance.txt).

Run from the repository root. Use private scratch output and a common
scratch Mesa shader cache for the paired runs. The headless wrapper checks
available memory and starts its own Intel Sway, Wayland and XWayland sockets.
The first PTY pair warms paths and the reported warm summaries omit it.
The sustained replay includes all four pairs. Run one workload at a time.

```bash
out=$(mktemp -d)
export MESA_SHADER_CACHE_DIR="$out/shaders"
for backend in wayland x11; do
    benchmarks/headless.sh "$backend" python3 -B benchmarks/cursor-idle.py \
        "$base" "$app" --seconds 3 --check-visibility --output "$out/idle-$backend.jsonl"
    benchmarks/headless.sh "$backend" python3 -B scripts/alpaca/benchmark.py \
        "$base" "$app" --trials 8 --blocks 128 --output "$out/pty-$backend.jsonl"
    benchmarks/headless.sh "$backend" python3 -B benchmarks/native.py \
        "$ghost" "$app" --cycles 1 --output "$out/graphics-$backend.jsonl"
    benchmarks/headless.sh "$backend" python3 -B benchmarks/cursor-transitions.py \
        "$base" "$app" --output "$out/routing-$backend.jsonl"
    benchmarks/headless.sh "$backend" python3 -B benchmarks/cursor-transitions.py \
        "$base" "$app" --ime --output "$out/ime-$backend.jsonl"
done
benchmarks/headless.sh wayland python3 -B scripts/alpaca/benchmark.py \
    "$ghost" "$app" --trials 4 --blocks 128 --output "$out/pty-ghostty.jsonl"
benchmarks/headless.sh wayland python3 -B scripts/alpaca/benchmark.py \
    "$base" "$app" --trials 4 --blocks 128 --soak 7 --output "$out/sustained-wayland.jsonl"
scripts/alpaca/x11.sh python3 -B scripts/alpaca/identity.py "$app" --upstream "$ghost"
```

The [compatibility procedure](../../COMPATIBILITY.md#reproduction) lists
the Xvfb shell, font, Pinfetch and LazyVim commands. The
[Wayland workflow procedure](../../COMPATIBILITY.md#additional-wayland-workflows)
lists the interactive TUI commands.

For the bounded ownership trace, build the standalone interposer with the
system C compiler and EGL/GObject headers. Run it only against isolated
reference binaries. The interposer records public constructors, GObject
weak notifications and successful public EGL destroys. A weak callback or
successful EGL destroy does not measure bytes reclaimed by the driver.
Match each lifecycle sample to the lowest task ID and compare events before
its monotonic timestamp. The earlier 50-cycle measurements and texture
reuse results are on
[perf/runtime-resource-lifecycle](https://github.com/SweetAlpac4/alpaca-terminal/tree/d401bf7db/benchmarks/n100-20261223).

```bash
cc -shared -fPIC -o "$out/ownership.so" benchmarks/window-ownership.c \
    $(pkg-config --cflags --libs gobject-2.0 egl) -ldl
benchmarks/headless.sh wayland env "LD_PRELOAD=$out/ownership.so" \
    "THESEUS_OWNERSHIP_TRACE=$out/ownership.tsv" python3 -B benchmarks/lifecycle.py \
    "$ghost" "$base" --workloads window tab --cycles 3 --pairs 1 --recovery 1 10 \
    --output "$out/ownership-lifecycle.jsonl"
```
