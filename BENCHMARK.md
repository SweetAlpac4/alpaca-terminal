# Linux performance baseline

**No performance claim or release sign-off.** The initial N100 trials used software X11.
The [Intel trials](#intel-graphics-in-a-private-compositor) use Wayland and
XWayland on a virtual output. Physical desktop parity remains open.

## Builds and host

- [Raw observations](benchmarks/n100-20261221) from 2026-12-21. The
  [reference workflow](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/50804467797)
  built a clean, detached Ghostty worktree at
  `83fb95624b0439ee660c2679b43b38c8b63769cd`. The tag was absent from
  the builder's refs, so the binary reported `1.4.0-HEAD+83fb95624`.
  The tested source equals the v1.4.0 commit.
- The first [Alpaca workflow](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/50806202052)
  built `17cc2f0869f47d5ee0a687cbaa2474a6a3e509c6`. Its build, smoke,
  archive, identity and input steps passed. A later push cancelled the
  job during VT tests. These are development artifacts.
- Both used hosted x86-64 Ubuntu 26.04 containers, Zig 0.17.0,
  `--release=fast -Dcpu=baseline`, two jobs, X11 and Wayland enabled and
  the same system-library flags in [build.sh](scripts/alpaca/build.sh).
  The reference and initial Alpaca archive SHA-256 values were verified.

```text
a6e36a38b2926f47eb75557b771a752771ff3f6f0fa67f3b55364bf87b178726  baseline.tar.gz
c86d57fa0e14b8f129d0448ceb1bdfa18ec5af657b7259c62a1bcc32ffaea0b0  app.tar.gz
```

Runtime was Ubuntu 26.04.1 LTS, kernel 7.0.0-48-generic, Intel N100,
four cores, 7,151 MiB usable memory and 4,095 MiB swap. The desktop uses
GNOME Wayland and i915. Benchmarks ran on a private Xvfb 1440×900×24
screen with Mesa OpenGL 4.5 software rendering, LP_NUM_THREADS=1, GTK
4.22.4, libadwaita 1.9.1, HarfBuzz 12.3.2, GSK GL and Python 3.14.4.
A native Wayland launch is recorded separately in [COMPATIBILITY.md](COMPATIBILITY.md).

## Reproduction

Prepare the isolated prefixes as described in [README.md](README.md).
Use a quiet machine, check RAM, swap and disk, and run each command
sequentially. Use a new directory each time. Keep failed logs separate.
No caches are dropped and no system-wide settings are changed.

```bash
set -eu
base=zig-out/baseline/bin/ghostty
app=zig-out/app/bin/alpaca-terminal
out=$(mktemp -d)
x=scripts/alpaca/x11.sh
"$x" python3 -B scripts/alpaca/benchmark.py "$base" "$app" \
  --trials 6 --graphics --output "$out/paired.jsonl"
"$x" python3 -B scripts/alpaca/surfaces.py "$base" "$app" \
  --trials 3 --output "$out/surfaces.jsonl"
"$x" python3 -B scripts/alpaca/benchmark.py "$base" "$app" \
  --trials 2 --soak 60 --output "$out/soak.jsonl"
"$x" python3 -B benchmarks/recovery.py "$base" "$app" \
  --output "$out/recovery.jsonl"
python3 scripts/alpaca/summarize.py "$out"
python3 benchmarks/details.py "$out"
```

The first two logs feed the summary. The details tool reads the paired
log and any additional soak and recovery logs. Each soak output row describes one
batch. Group by candidate and trial before interpreting repeat sessions.
The benchmark logs record environment, monotonic timestamps, tick rate,
geometry, memory and executable digests. Surface trials use the same pair
and wrapper, with a new home every time. The host ran a normal desktop
session without fixed CPU clocks or forced memory pressure.

## Initial comparison

Values are medians with observed minimum and maximum in brackets. Each
candidate ran six times in alternating AB/BA order. The first run had its
own empty HOME and XDG tree. The remaining five reused it. Startup runs
from spawning the terminal to a Python PTY child signalling over a FIFO.
It includes interpreter startup. A visible first frame may arrive later.
The fresh-home row has one sample per terminal. No OS-cold data is available.

| Metric | Ghostty | Alpaca |
|---|---:|---:|
| Fresh home, ms | 1310.15 | 1363.69 |
| Warm, ms | 468.23 [460.28, 482.11] | 470.16 [458.63, 480.30] |
| Idle PSS, MiB | 185.96 [184.28, 263.95] | 185.87 [184.11, 264.27] |
| Idle USS, MiB | 155.55 [152.45, 233.43] | 155.44 [152.31, 233.76] |
| Idle RSS, MiB | 228.19 [227.78, 305.88] | 227.86 [227.75, 306.29] |
| Idle threads | 14 [14, 14] | 14 [14, 15] |
| Idle file descriptors | 36 [36, 36] | 36 [36, 36] |
| Idle CPU, % of a core | 10.47 [9.97, 10.97] | 10.30 [9.64, 10.97] |
| Active CPU, % of a core | 151.59 [146.16, 159.87] | 162.66 [157.36, 168.45] |
| Output to cursor reply, MiB/s | 51.49 [48.93, 55.86] | 55.73 [50.81, 65.80] |
| PSS at output reply, MiB | 233.76 [232.08, 311.79] | 233.73 [231.97, 312.14] |
| PSS one second later, MiB | 186.69 [185.01, 264.72] | 186.66 [184.90, 265.07] |
| Kitty burst to cursor reply, ms | 15.35 [11.23, 25.87] | 13.03 [8.29, 18.53] |

All non-startup rows include the first run. The high memory samples
coincided with a fresh home. The actual stable PTY measured 99×29 after
one second, despite a 100×32 window request. The idle interval was three
seconds. Linux /proc counters cover the terminal PID, excluding the
child, display server and compositor. CPU is the change in user and system
ticks over elapsed wall time, with 100 Hz ticks. RSS includes shared pages,
PSS prorates them, and USS here sums Private_Clean and Private_Dirty from
smaps_rollup. HugeTLB is recorded separately. GPU reservations are excluded
from these calculations.

Each batch writes 131,072 lines of 80 digits and a newline, 10.125 MiB
before PTY translation. The final cursor reply fences parsing. Median
CPU time from idle to reply was 315 ms versus 310 ms. The higher active
percentage for Alpaca occurred over shorter intervals. The PSS increase
of about 48 MiB fell substantially after one second. In all five warm
pairs the idle-to-settled increase was 748–752 KiB versus 808 KiB.
This small recurring difference deserves checking on more runs. It covers
the whole process, including caches and rendering, so cannot be attributed
exclusively to scrollback. The Kitty workload transmits 256 overlapping RGB
images with unique IDs and checks final red and green pixels. It gives
neither per-frame presentation latency nor proof that all images drew.

## Surface lifecycle

Three pairs used real key events and live PTYs. Each snapshot followed a
one-second wait after reaching the requested child count.

| Step | Median PSS MiB, Ghostty / Alpaca | Threads | FDs |
|---|---:|---:|---:|
| First tab | 259.60 / 259.81 | 14 / 14 | 37 / 37 |
| Two tabs | 294.90 / 295.33 | 18 / 18 | 55 / 55 |
| Right split | 321.13 / 321.51 | 22 / 22 | 75 / 77 |
| Pane closed | 320.03 / 325.42 | 18 / 18 | 53 / 53 |
| Tab closed | 328.76 / 329.21 | 14 / 14 | 36 / 36 |

Threads returned to the starting level in each run. All three children
recorded SIGHUP and exited. Median paired PSS retained above the first
snapshot was 69.24 / 69.62 MiB one second after closing the second tab.
Repeat cycles with longer recovery times are needed to distinguish caches
from unbounded growth.

## Repeated output

Two 60-second sessions per build ran 50 batches each with one-second
pauses. Each build processed 1,012.5 MiB. All four sessions exited cleanly.

| Session | Median MiB/s | Median CPU ms per batch | First → last settled PSS, MiB |
|---|---:|---:|---:|
| Ghostty fresh | 54.86 | 290 | 262.75 → 258.76 |
| Alpaca fresh | 54.58 | 290 | 262.64 → 258.37 |
| Ghostty warm | 54.50 | 285 | 185.02 → 180.50 |
| Alpaca warm | 53.56 | 290 | 184.99 → 180.46 |

The early throughput advantage did not repeat. Across 100 batches per
build median CPU time was 290 ms on each side. Correlated batches are not
independent launch trials. These short sessions leave long-running stability
open.

## Ten tab cycles

To check retained memory, [recovery.py](benchmarks/recovery.py) repeated
tab creation and closure ten times while keeping the first PTY alive. Each
of four new processes started with an empty home. The second pair reversed
launch order. Each tab was open for at least a second. The final tab close
was followed by samples at about 1, 5, 15 and 30 seconds. The test used the
initial pair of executables, with hashes checked by details.py.

| Trial | Initial PSS MiB | After 1 close | After 10 closes | After 30 s | FDs at 30 s |
|---|---:|---:|---:|---:|---:|
| Ghostty 1 | 261.84 | 311.19 | 345.79 | 338.80 | 37 |
| Alpaca 1 | 261.92 | 308.92 | 384.63 | 384.63 | 36 |
| Alpaca 2 | 261.88 | 312.19 | 332.83 | 332.83 | 36 |
| Ghostty 2 | 261.94 | 309.48 | 358.76 | 358.76 | 37 |

All four runs had 12 threads by the last sample and each confirmed 11
hangups on exit. The large PSS increases did not disappear after 30 seconds.
Alpaca finished above the reference once and below it once. More cycles and
a breakdown of anonymous mappings and graphics allocations are needed.
Neither a leak nor equivalence has been established.

## Follow-up build

The [follow-up run](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/50808243768)
at `f84c064d013a41c8d082529bbf60d40c3ce63079` changed only first-run
instructions and comments under src. The application steps passed, but the
subsequent VT step failed. The [second data set](benchmarks/n100-20261221/final)
comes from that run's downloaded development binary and the same pristine
reference. Both archives verified against the CI manifest, and the embedded
MIT file and commit IDs matched the repository.

```text
b35bda51b692f1e078558e574e427830299b1a9bbf027e9886b37b54d1a42d5e  app.tar.gz
c3d19a8d18ab72d468008a83642b89247bd11b9541b7df6b86f21590c31b711c  NOTICES.tar.gz
```

The second series used the same six-pair output and three-pair surface
procedures. The numbers below again show median [minimum, maximum].

| Metric | Ghostty | Alpaca |
|---|---:|---:|
| Fresh home, ms (one each) | 1329.89 | 1415.17 |
| Warm, ms | 470.91 [457.41, 499.84] | 472.09 [452.02, 497.04] |
| Idle PSS, MiB | 184.79 [184.66, 262.43] | 184.57 [184.43, 262.45] |
| Idle USS, MiB | 152.96 [152.74, 230.54] | 152.72 [152.59, 230.57] |
| Idle RSS, MiB | 228.69 [228.59, 306.30] | 228.48 [228.30, 306.37] |
| Idle threads / FDs | 14 / 36 | 14 / 36 |
| Idle CPU, % of a core | 10.30 [9.97, 10.30] | 10.63 [9.63, 10.98] |
| Active CPU, % of a core | 162.86 [150.98, 166.70] | 155.19 [146.28, 160.43] |
| Output to cursor reply, MiB/s | 54.86 [49.51, 77.07] | 51.53 [45.29, 60.66] |
| PSS at output reply, MiB | 232.71 [232.60, 310.38] | 232.42 [232.29, 310.34] |
| PSS one second later, MiB | 185.64 [185.53, 263.31] | 185.33 [185.22, 263.27] |
| Kitty burst to cursor reply, ms | 12.36 [10.52, 15.74] | 13.91 [9.30, 21.76] |
| PSS after Kitty pixels, MiB | 185.29 [185.12, 269.27] | 192.52 [184.92, 264.77] |
| PSS with three panes, MiB | 320.90 [320.82, 321.46] | 321.06 [320.98, 322.13] |
| PSS after closing the extra tab, MiB | 325.63 [324.66, 329.37] | 325.56 [322.26, 330.85] |

The output and graphics timings switched direction compared to the first
series. In this batch warm idle-to-settled PSS grew by 868–888 KiB on
Ghostty and 759–808 KiB on Alpaca. Even the unchanged reference varied.
The one-batch CPU medians were 315 and 325 ms. Neither series can be
discarded. Investigate the fresh-home penalty, post-graphics variation
and tab retention before claiming performance parity.

In a repeat with the same 60-second minimum, the two Ghostty sessions
completed 50 and 50 batches and the Alpaca sessions 50 and 51. The final
batch count depends on the deadline. Fresh and warm session medians were
54.41 and 52.45 MiB/s for Ghostty and 55.70 and 54.30 MiB/s for Alpaca.
The first-to-last settled PSS fell by 4.0–4.6 MiB in all four sessions.
This time Alpaca led in sustained output but trailed in short bursts.
Account for clock, load and shared-page variability before drawing conclusions.

### Fresh-home order control

The normal harness always starts the reference first on a fresh home.
The additional probe uses the same workload, gives every run a new HOME
and XDG tree, and alternates order in each of six pairs.

```bash
"$x" python3 -B benchmarks/fresh.py "$base" "$app" --output "$out/fresh.jsonl"
```

Fresh profiles took 1341.32 [1303.00, 1356.75] ms for Ghostty and
1340.02 [1325.40, 1359.66] ms for Alpaca in this series. The apparent
initial penalty did not persist in the order-controlled comparison.

## Intel graphics in a private compositor

Session 02 used the reference from 50804467797 and the verified application
from 50811001340, both release-fast builds. [Raw trials](benchmarks/n100-20261221/native)
include executable hashes. The same N100 ran Sway 1.11, wlroots 0.19.2,
GLES2, a headless 1280×800 output, GTK GSK GL and Mesa 26.0.8. Sway logged
Mesa Intel(R) Graphics (ADL-N). Both terminals reported OpenGL 4.6.
Each backend had six alternating pairs. Sway tiled the terminals at 127×37
on Wayland and 127×35 on XWayland. Compare builds within a backend only.

The table uses the five warm pairs per backend, medians [min, max]. The
first pair has a fresh profile and is retained in the logs. CPU covers the
terminal PID, with one core at 100%. Idle sampling spans three seconds at
100 ticks/s, so a single tick is about 0.33 percentage points. The active
interval ends at the cursor reply after 10.125 MiB, before presentation
is guaranteed. Settled samples follow one second later.

| Backend and metric | Ghostty | Alpaca |
|---|---:|---:|
| Wayland startup ms | 370.76 [359.67, 373.82] | 374.48 [363.88, 376.30] |
| Idle PSS MiB | 79.91 [79.85, 79.96] | 79.68 [79.65, 79.76] |
| Idle USS MiB | 56.64 [56.57, 56.68] | 56.44 [56.39, 56.45] |
| Idle CPU % | 0.33 [0.33, 0.67] | 0.66 [0.33, 0.67] |
| Active CPU % | 130.33 [117.69, 130.92] | 119.50 [109.98, 129.85] |
| MiB/s | 54.47 [53.65, 57.46] | 60.19 [51.09, 71.62] |
| At reply PSS MiB | 128.36 [128.30, 128.44] | 128.18 [128.15, 128.25] |
| Settled PSS MiB | 81.95 [81.88, 82.02] | 81.77 [81.74, 81.83] |
| XWayland startup ms | 448.79 [433.01, 456.07] | 444.48 [431.14, 487.18] |
| Idle PSS MiB | 78.15 [78.08, 78.22] | 78.02 [77.86, 78.13] |
| Idle USS MiB | 57.72 [57.63, 57.80] | 57.65 [57.49, 57.72] |
| Idle CPU % | 0.33 [0.00, 0.66] | 0.33 [0.00, 0.67] |
| Active CPU % | 119.83 [112.42, 131.28] | 115.13 [111.71, 124.62] |
| MiB/s | 56.96 [51.75, 60.16] | 55.91 [53.87, 60.68] |
| At reply PSS MiB | 126.15 [126.08, 126.22] | 126.07 [125.92, 126.18] |
| Settled PSS MiB | 79.77 [79.71, 79.85] | 79.72 [79.55, 79.84] |

All 24 launches exited successfully. Startup and throughput rankings change
with backend. The Wayland idle difference is one tick. A follow-up on the same compositor used a shell blocked on read, a
three-second settling delay and two AB/BA pairs with 20-second idle
intervals. Ghostty recorded 8 and 7 ticks, Alpaca 6 and 6 at 100 Hz.
The short-sample direction did not recur. The 19 threads present at both
endpoints had 235 and 236 scheduler dispatches on Ghostty, 235 and 238 on
Alpaca. Two threads per process disappeared during sampling. Dispatches
from /proc/PID/task/TID/schedstat do not measure wakeups directly.

Use the verified trees above, a new output directory, Sway, swaybg, grim,
wtype, xdotool, Xwayland, dbus-run-session and an accessible i915 renderD128. Run
one command at a time with ample memory and stop on pressure. The wrapper
starts its own compositor, temporary home and private bus.

```bash
set -eu
out=$(mktemp -d)
for backend in wayland x11; do
  benchmarks/headless.sh "$backend" python3 -B scripts/alpaca/benchmark.py \
    "$base" "$app" --trials 6 --output "$out/$backend.jsonl"
  benchmarks/headless.sh "$backend" python3 -B benchmarks/native.py \
    "$base" "$app" --output "$out/$backend-cycles.jsonl"
done
benchmarks/headless.sh wayland python3 -B benchmarks/idle.py "$base" "$app" --output "$out/idle.jsonl"
```

### Intel surface recovery

Each of two AB/BA pairs per backend uses a new profile for graphics, then
reuses that profile in a separate process for ten cycles. Each cycle opens
a tab and right split, closes the split, verifies the restored PTY width,
then closes the tab. The original PTY must survive until the final close.
The helper in surfaces.py checks the cursor after reflow. Sampling waits
450 ms after the child count changes, extended to one second for the
three-PTY XWayland case. Recovery is ten more seconds after the last
closed sample. All values below are MiB. The i915 column shows the
terminal's DRM client resident system memory, including shared buffers.
It can overlap process mappings. Never sum it with PSS or USS.

| Backend, process | Initial → recovered PSS | Δ anonymous PSS | Δ USS | i915 initial → recovered |
|---|---:|---:|---:|---:|
| Wayland Ghostty 1 | 80.44 → 144.96 | 63.80 | 64.25 | 64.79 → 128.59 |
| Wayland Alpaca 1 | 80.09 → 147.85 | 67.02 | 67.48 | 64.79 → 114.41 |
| Wayland Alpaca 2 | 80.15 → 144.28 | 63.38 | 63.85 | 64.79 → 115.98 |
| Wayland Ghostty 2 | 80.39 → 144.51 | 63.43 | 63.86 | 64.79 → 150.67 |
| XWayland Ghostty 1 | 78.70 → 138.72 | 59.58 | 59.76 | 74.71 → 72.84 |
| XWayland Alpaca 1 | 78.47 → 141.42 | 62.54 | 62.69 | 74.73 → 68.78 |
| XWayland Alpaca 2 | 78.64 → 141.15 | 62.09 | 62.25 | 74.61 → 74.79 |
| XWayland Ghostty 2 | 78.65 → 140.54 | 61.45 | 61.62 | 74.71 → 72.75 |

All eight terminal processes recorded clean exit with 21 distinct child
hangups each. The XWayland wrapper reported failure after its final exit
row without a Python traceback. Treat that batch as diagnostic evidence.
The ten-cycle logs contain 168 hangups and all those PIDs were absent
at recheck. The wrapper file was edited during the batch, so a harness
issue is possible. A separate XWayland run with the final wrapper and
`--cycles 1` exited zero across four processes and 12 children
(x11-recheck.jsonl). It does not clear the longer run.
The lowest sampled available memory was 3,354,560 KiB. Each process had
19–20 threads and 26–28 descriptors at recovery.

Median PSS retained after ten cycles was 64.32 / 65.94 MiB on Wayland
and 60.96 / 62.73 MiB on XWayland (Ghostty / Alpaca). Most of the change
is anonymous PSS. XWayland shows retention even with nearly flat or lower
DRM residency. The two XWayland Alpaca observations exceed the paired
reference by 2.93 and 0.63 MiB. Two pairs cannot settle the difference.
Repeat on a quiet host, separating tabs from splits and comparing the
same number of cycles after warm-up. Sample /proc/PID/smaps by mapping
and i915 fdinfo by unique client at longer recovery intervals. Establish
whether growth plateaus before drawing conclusions about leaks or parity.

## Remaining gates

- For true OS-cold trials, launch one build first after a clean boot on
  each of several matched boots, alternate the build and measure both
  PTY readiness and first visible content. No forced cache eviction on a
  user's working machine.
- Compare accelerated Wayland and X11 separately on Intel hardware. Measure
  frame times, input latency during output, CPU wakeups and GPU residency.
  Test realistic prompts and mixed scrollback including random data and
  wide text. Check scroll-to-history as well as initial ingestion.
- Repeat on a dedicated host under controlled, monitored memory pressure.
  Log available RAM, swap, memory PSI and OOM events. Stop if the host
  becomes unresponsive. Never infer exclusive memory from reserved space.
- Run multi-hour idle and interactive sessions with repeated tab cycles,
  applications, suspend/resume and recovery. For an extended output-only
  run, use the same harness with a new file and increase --soak to 28800
  on a dedicated host. Time is per trial and binary. Confirm teardown and
  inspect mapping growth. The one-minute runs here do not cover this.

## Owner observation on 0.1.0-dev

| Owner-reported workload | RSS MiB | PSS MiB | USS MiB |
|---|---:|---:|---:|
| Background Ghostty | 95.91 | 71.63 | 62.32 |
| Active Alpaca | 225.41 | 161.48 | 133.32 |

Different activity and unknown sampling conditions make this unsuitable
for a regression or improvement claim. Keep the matched data above as the
reference. Extended trials and retention diagnosis are beta requirements.

## Interpreting the Rust harness

The isolated fixture has no shipping CPU or memory measurements. The
Rust and ctypes checks in [compatibility](COMPATIBILITY.md#developer-vt-checks-after-alpha)
compare correctness only. The production experiment proposed in
[the roadmap](ROADMAP.md#first-production-candidate) has its own
installation workload. Do not use the terminal startup table to infer
an installer speedup.

## Launcher registration

Twelve alternating pairs on the N100 used separate disposable homes on ext4.
Both implementations used the same two verified alpha trees, one from the
published archive and one from the alpha CI archive. The paths differed and
the terminal binaries had the same hash. Python 3.14.4, Rust 1.99.1 and
desktop-file-utils 0.28 ran with four CPUs. Available RAM stayed above
2,388,192 KiB during the paired trials. There was no cold boot or cache flush.
First use here means an empty registration profile.

Wall and CPU times are medians in ms [minimum, maximum]. Replacement and
rollback each include both the removal and installation invocation.

| Phase | Python wall | Rust wall | Python CPU | Rust CPU |
|---|---:|---:|---:|---:|
| First install | 81.51 [69.34, 102.13] | 10.44 [7.97, 13.06] | 75.58 [64.26, 95.06] | 5.43 [3.55, 8.33] |
| First removal | 70.39 [67.28, 86.30] | 3.85 [3.01, 5.36] | 66.81 [64.37, 81.08] | 1.69 [1.06, 3.00] |
| Warm install | 76.37 [72.10, 88.20] | 10.66 [7.26, 19.54] | 70.62 [67.01, 81.68] | 6.04 [3.35, 9.94] |
| Replacement | 152.61 [141.48, 163.75] | 15.04 [10.63, 19.57] | 143.04 [132.91, 154.41] | 8.10 [4.48, 11.16] |
| Rollback | 145.92 [143.26, 169.23] | 15.41 [12.01, 19.21] | 137.29 [134.70, 156.87] | 8.12 [5.58, 11.18] |
| Removal after rollback | 73.79 [66.24, 77.34] | 4.97 [3.44, 5.67] | 69.90 [63.16, 74.22] | 2.22 [1.48, 2.73] |

CPU uses wait4 and includes the reaped desktop validator. The sampled
helper-only warm-install peaks were 9,483.5 [9,470, 9,504] KiB PSS and
8,748 [8,744, 8,776] KiB USS for Python. Rust recorded 520.5 [513, 541] KiB
PSS and 508 [500, 528] KiB USS. All 192 invocations yielded at least one
reading. Short memory peaks can fall between smaps_rollup reads.
USS sums private pages. The validator's mappings are excluded.

The stripped executable was 426,104 bytes or 205,450 bytes compressed with
gzip level 9. The Python file was 6,842 bytes or 2,285 bytes compressed.
The latter size excludes the interpreter. Rust ran with a validator-only
PATH and uses libc, libgcc_s and the system loader. The app archive still
uses the Python helper by default. Both helpers completed every measured
operation and all 80 injected interruption or error cases recovered. These
measurements describe the optional registration process only.

[Raw paired samples](benchmarks/n100-20261222/registration.jsonl)
include artifact hashes, resource samples and per-process memory data.
Reproduce with `python3 -B benchmarks/registration-timing.py RUST PREVIOUS CURRENT NEW_OUTPUT --work SCRATCH`.
Put SCRATCH on the same filesystem for both candidates.

## Day 3 runtime lifecycle

The reference is Ghostty `83fb95624b0439ee660c2679b43b38c8b63769cd`
and the Alpaca baseline is develop `1c5641488b17acd20cd072a466a99230b0ebcbc0`
from the sealed native trial. The matching executable SHA-256 values are
`ee7d1c5e0b412641583f8c3572111548aac5a484b9ef6784792d19a3eadac930` and
`8979e6ba4fe3fc08be5641eed01610f74480a895fb1b629a3782bf9192e90ee5`.
See the [raw records](benchmarks/n100-20261223). The N100 used the private
1280×800 Sway compositor and Mesa Intel graphics. The shared host
experienced substantial background I/O pressure. Timing and dispatch data
describe these runs on that host.

### Isolated surface costs

Each workload launches a fresh application and verifies PTY replies at the
initial geometry, after splitting or tiling and after restoring the original
pane. Each cycle creates and closes one tab, split or window. Both test
programs use the same flags and synthetic child. The ten-cycle Wayland
runs used fresh per-process Mesa caches. The previous combined workload
opened a tab and a split in the same cycle and first ran a graphics test
in the same profile.

Values are medians [min, max] in MiB across two AB/BA pairs. The first-open
delta includes resources initialized for the second surface. The settled
delta subtracts the one-surface sample from the same process.

| Wayland workload | Ghostty first-open PSS delta | Alpaca first-open PSS delta | Ghostty PSS delta 10 s after 10 closes | Alpaca PSS delta 10 s after 10 closes |
|---|---:|---:|---:|---:|
| Tab | 4.53 [4.45, 4.60] | 4.21 [4.04, 4.39] | 14.32 [11.05, 17.59] | 13.63 [11.96, 15.30] |
| Split | 4.14 [4.10, 4.18] | 4.26 [4.25, 4.26] | 17.13 [10.69, 23.57] | 11.01 [10.83, 11.18] |
| Window | 5.19 [5.00, 5.39] | 5.05 [4.96, 5.13] | 16.39 [15.31, 17.47] | 19.51 [19.45, 19.57] |

The split PSS outlier came from file-backed PSS. Anonymous split
retention was 10.62 [10.54, 10.70] MiB on Ghostty and 10.78
[10.57, 10.99] MiB on Alpaca. The first-open USS deltas for tab, split and
window were 4.32/4.17, 4.10/4.23 and 5.16/5.02 MiB respectively
(Ghostty/Alpaca). All twelve runs returned to the starting FD count or one below it and
observed eleven child hangups each. DRM system residency was measured
separately from process PSS and USS.

The XWayland ten-cycle runs followed the warm Wayland trials in the
same scratch shader cache. They used fresh application profiles.

| XWayland workload | Ghostty first-open PSS delta | Alpaca first-open PSS delta | Ghostty PSS delta 10 s after 10 closes | Alpaca PSS delta 10 s after 10 closes |
|---|---:|---:|---:|---:|
| Tab | 8.17 [8.16, 8.19] | 8.06 [8.03, 8.10] | 16.27 [16.18, 16.36] | 16.10 [16.05, 16.14] |
| Split | 7.67 [7.57, 7.77] | 7.66 [7.61, 7.71] | 16.58 [16.53, 16.64] | 16.59 [16.38, 16.81] |
| Window | 20.88 [11.21, 30.55] | 11.15 [11.12, 11.18] | 35.32 [23.30, 47.34] | 28.13 [27.21, 29.04] |

XWayland tab and split deltas were close. Opening the first test
window produced a large increase in the first Ghostty window trial.
The second Ghostty window trial retained less than either Alpaca
trial. All twelve trials verified eleven hangups each.

### Longer Wayland tab series

The 100-cycle series shared a scratch Mesa shader cache. The cursor
probe warmed it before the series, and the first tab trial could still
populate entries unique to tab creation. Ghostty's first run kept
48.57 MiB at 120 seconds. The second run kept 21.45 MiB. Alpaca kept
21.66 and 21.71 MiB. The four-way median and range therefore exaggerate
the comparison between the unchanged builds. The second Ghostty
run is a useful ordering control and is reported with both Alpaca runs.

| Build and order | Closed 10 | Closed 25 | Closed 50 | Closed 100 at 120 s |
|---|---:|---:|---:|---:|
| Ghostty, first launch | 47.24 | 48.16 | 48.33 | 48.57 |
| Ghostty, final launch | 17.92 | 19.27 | 19.99 | 21.45 |
| Alpaca, median of two launches | 17.85 | 19.24 | 19.98 | 21.68 |

The values are incremental PSS in MiB. Between the 1 and 120 second
samples the four runs recovered at most 0.13 MiB PSS. Anonymous PSS
stayed flat over that interval. From cycles 50 to 100 it still grew
about 1.5–1.7 MiB in the later launches. The rate was much lower than
the first ten cycles. All four runs verified 101 hangups each and
returned to the original FD count or one below it.

The first Ghostty run gained 31.84 MiB in the main heap and 16.17 MiB
in anonymous mappings with the layout of secondary glibc heaps. The
first Alpaca run gained 8.38 and 13.14 MiB in those same categories.
This is evidence of heap-backed retention and strong order sensitivity.
The heap layout and PSS describe resident pages, including holes inside
allocator heaps. They cannot distinguish live objects from free space.

In a diagnostic AB/BA control, both sides ran the same Alpaca binary.
The second side used glibc's two-arena limit only for the test process.
Ten seconds after 25 tabs closed, incremental PSS was 20.59
[19.61, 21.56] MiB with the default and 14.70 [14.66, 14.73] MiB
with the limit. Anonymous PSS declined from 19.88 [18.86, 20.91] to
14.05 [14.03, 14.08] MiB. The 64 MiB layout heuristic counted 24
secondary heap mappings in each default trial and one in each capped
trial. Some residency shifted to the main heap. This shows that allocator
policy affects retention. A global arena cap also affects concurrent allocations from
GTK, the driver and the native engine. The cap served only as a diagnostic
control. The evidence supports rejecting process-wide trimming, aggressive
cache eviction and periodic cleanup as responses to this workload.

### Longer Wayland split and window series

One warm A/B pair per workload exercised fifty splits and fifty
windows. The figures below are incremental PSS in MiB. Descriptors
and threads returned to within two of their initial counts in each
process. All 204 PTY children reported hangup and exited.

| Workload and build | Closed 10 | Closed 25 | Closed 50 at 30 s |
|---|---:|---:|---:|
| Split, Ghostty | 17.34 | 18.86 | 18.65 |
| Split, Alpaca | 18.27 | 19.79 | 19.51 |
| Window, Ghostty | 25.53 | 35.87 | 39.93 |
| Window, Alpaca | 22.45 | 33.50 | 36.70 |

The windows continued to add resident memory after cycle 25. Their
PSS declined by about 0.53 MiB between seconds 1 and 30 after closing,
while the split samples stayed flat over that interval. The split series
still reported approximately 150–152 MiB of i915 system residency at
30 seconds, compared with about 55 MiB initially. The driver counter
includes shared allocations. Object-level buffer attribution and
longer window recovery remain open.

In a separate single-tab `strace` control, each executable recorded
five successful i915 context creates and two explicit destroys over
its process lifetime. The app and test children exited cleanly in
both runs. The [normalized ioctl rows](benchmarks/n100-20261223/i915-context-ioctls.jsonl)
omit pointer addresses. This trace covers driver ioctls and cannot
match every allocation to a GTK object, EGL context or DMA-BUF owner.

### Source paths

- GTK closes or unparents the surface before `Surface.finalize` removes
  the core surface from the app and deinitializes it. The core joins
  renderer and I/O workers, deinitializes the VT page lists and releases
  its reference to the application font grid. Font grids with matching
  keys share CPU atlas and face state. The keepers and exits in the PTY
  fixture verify child ownership. The samples track terminal process
  threads and descriptors through these steps.
- `PageList.deinit` releases its tracked pins, page backings and pools.
  The Linux page pool preheats four demand-paged slots, whose virtual
  size differs from its resident size. Compression uses one-shot
  incremental work after relevant terminal mutations and disarms when
  caught up. The short PTY fixture exercises geometry and a small active
  page footprint. It does not attribute any observed allocation to
  compression or a large scrollback.
- The renderer releases swap-chain buffers and shaders on the render
  thread. It releases Kitty and background image state at thread exit
  before unbinding the per-surface EGL context. GTK keeps its own
  imported textures and plane FDs until references are released. The
  renderer charges geometry and atlas textures per frame slot.
  Additional system DRM residency can include buffers shared with GDK
  or the compositor. The mapping samples alone cannot assign live
  bytes within an anonymous heap to Mesa, GTK or Zig.
- The pinned renderer starts a 600 ms cursor timer before the first
  frame. Each tick posts a second async renderer event even when
  DECSCUSR selects a steady cursor or DEC mode 25 hides it. The native
  cursor fixture checks magenta pixels during steady, blink, hide and
  restoration phases before measuring idle dispatches. The PTY read
  and gather threads block while idle. The separate 200 ms termios
  poll accounts for the I/O thread's five dispatches per second and
  detects canonical no-echo input, including password prompts.
  Changes to that poll require an equivalent source of mode changes.
- The source candidate arms the blink timer only after a render state
  where the blink phase can affect pixels. Focus, visibility, cursor
  modes, preedit, password state and synchronized output determine
  eligibility. It starts eligible cursors in the visible phase and
  preserves the existing 600 ms interval.
- The renderer already marks deleted Kitty images for unloading. For
  each replacement or animation generation, `Image.upload` allocates
  a texture and then releases the previous one, even for identical
  dimensions. The OpenGL candidate updates the existing RGBA texture
  with a subimage upload when dimensions match. These textures are
  private to the surface renderer, which finishes the previous frame
  before uploading again. GTK imports the separate presentation
  targets. Resized images and update failures still use the existing
  texture allocation path. GPU residency and frame timing effects
  require candidate measurements.

### Runtime candidate

The guarded app build tested `d326cf3ffc8b1268fa1d45eb328e214a29466653`.
The executable SHA-256 is
`c1146c9c6e71cc6e70e86f6644d35bff2c1ce2ce1511d6d7598485d5cf167f77`.
The native AB/BA cursor runs measured five-second dispatch counts.
Both builds passed the actual pixel checks for steady, hidden, blinking,
workspace occlusion and restoration.

| Backend and cursor phase | Develop renderer dispatches | Candidate renderer dispatches |
|---|---:|---:|
| Wayland, steady | 16 [16, 16] | 0 [0, 0] |
| Wayland, hidden by the application | 16.5 [16, 17] | 0 [0, 0] |
| Wayland, blinking after showing cursor | 16 [16, 16] | 16.5 [16, 17] |
| Wayland, occluded workspace | 18 [16, 20] | 17 [16, 18] |
| XWayland, steady | 16 [16, 16] | 0 [0, 0] |
| XWayland, hidden by the application | 16 [16, 16] | 0 [0, 0] |
| XWayland, blinking after showing cursor | 16 [16, 16] | 16 [16, 16] |
| XWayland, occluded workspace | 0 [0, 0] | 0 [0, 0] |

The termios thread continued to dispatch about 25 times in five seconds.
Moving the test window off-screen via a workspace switch left both
threads active in the private Wayland compositor. The probe establishes
pixel occlusion. Core focus and suspend notification delivery needs a
separate trace for that transition. Both threads were idle while the
same workspace was occluded on XWayland. The complete short samples include
only a handful of CPU ticks, so dispatch counts are more informative
than whole-process CPU percentages here.

The 256×256 RGB Kitty workload uploaded, replaced, animated, resized,
scrolled and deleted an image five times per launch. Each build produced
the same sampled colour spans and transparency. Wayland had 1,890
matching spans per solid colour and 1,290 after scrolling two rows.
XWayland had 1,815 and 1,185. Deletion left zero coloured spans. The
terminal and all synthetic children exited.

| Backend and graphics metric | Develop | Candidate |
|---|---:|---:|
| Wayland settled PSS delta MiB | 2.69 [2.48, 2.90] | 2.27 [2.25, 2.28] |
| Wayland final i915 residency MiB | 56.94 [56.81, 57.06] | 57.00 [56.62, 57.38] |
| Wayland i915 render time delta ms | 195.93 [192.23, 199.63] | 210.80 [204.31, 217.28] |
| XWayland settled PSS delta MiB | 1.87 [1.85, 1.89] | 1.89 [1.78, 2.00] |
| XWayland final i915 residency MiB | 62.93 [62.62, 63.25] | 65.00 [63.37, 66.63] |
| XWayland i915 render time delta ms | 233.55 [211.00, 256.11] | 214.07 [206.09, 222.04] |

The PSS and engine-time deltas use the sample before transmission within
each process. The engine counter includes the full sequence, with
screenshot checks between protocol operations. It measures
aggregate engine work rather than presentation latency or the duration
of an individual upload. The graphics trade-off varies by backend.
In a separate Wayland run against pinned Ghostty, settled PSS growth was
2.58 [2.53, 2.63] and 2.33 [2.23, 2.43] MiB. Engine time was 213.76
[206.99, 220.52] and 210.22 [204.53, 215.92] ms across two pairs.

The PTY replay measured startup through the child's ready response
and throughput through a cursor reply after 10.125 MiB. The table
excludes the first pair of each four-pair series, which used fresh
profiles. CPU use while idle was about 0.33% of one core across the
warm samples.

| Comparison and metric | Reference | Candidate |
|---|---:|---:|
| Develop, Wayland startup ms | 384.17 [357.84, 387.76] | 364.56 [364.14, 368.03] |
| Develop, Wayland idle PSS MiB | 73.62 [73.59, 73.73] | 71.44 [71.38, 71.45] |
| Develop, Wayland output MiB/s | 58.61 [56.52, 61.42] | 55.67 [55.16, 55.86] |
| Develop, XWayland startup ms | 443.76 [437.91, 455.75] | 455.68 [451.58, 480.07] |
| Develop, XWayland idle PSS MiB | 74.54 [74.35, 76.93] | 72.27 [72.26, 72.29] |
| Develop, XWayland output MiB/s | 57.55 [54.28, 60.27] | 59.06 [58.62, 62.20] |
| Ghostty, Wayland startup ms | 371.21 [363.02, 373.60] | 367.75 [367.40, 369.44] |
| Ghostty, Wayland idle PSS MiB | 70.08 [70.06, 70.14] | 71.52 [71.39, 71.55] |
| Ghostty, Wayland output MiB/s | 58.10 [57.70, 62.60] | 59.79 [57.25, 61.85] |

The ten-pair repeat had nine warm pairs. Develop and the candidate
measured 57.06 [54.86, 62.59] and 58.59 [49.30, 62.60] MiB/s
respectively. The candidate trailed in six of nine pairs, with a
paired median delta of −3.49 MiB/s and a 95% paired-bootstrap interval
of [−3.85, +4.92] MiB/s from 5,000 resamples. Process CPU time was
230 ms median in both builds. Paired startup differed by −0.29 ms
median [−22.31, +18.46]. Background I/O pressure and the mixed results
leave the throughput difference unresolved.

In the matched candidate Wayland tab series, first-open incremental
PSS was 8.59 [8.52, 8.65] MiB on develop and 8.41 [8.25, 8.58] MiB
on the candidate. USS was 8.54 [8.48, 8.61] and 8.38 [8.22, 8.54] MiB.
At ten seconds after ten closes, incremental PSS was 17.72
[17.64, 17.81] and 17.99 [17.91, 18.07] MiB. The application changes
did not meet the per-surface, retention or idle PSS objectives.

The standalone cursor change has clear dispatch and pixel results.
Hold integration of the combined branch while the Wayland graphics
cost and PTY throughput variability remain unresolved.

### Reproduction

Use the retained artifacts verified above and a new output directory.
Use a scratch Mesa shader cache shared only by the paired warm trials.
The original ten-cycle Wayland command used fresh caches and omitted
`MESA_SHADER_CACHE_DIR`. Use `x11` for XWayland under the same wrapper.

```bash
out=$(mktemp -d)
export MESA_SHADER_CACHE_DIR="$out/mesa"
mkdir "$MESA_SHADER_CACHE_DIR"
benchmarks/headless.sh wayland python3 -B benchmarks/cursor-idle.py \
  "$base" "$app" --seconds 5 --output "$out/cursor-wayland.jsonl"
benchmarks/headless.sh wayland python3 -B benchmarks/cursor-idle.py \
  "$app" "$candidate" --seconds 5 --check-visibility \
  --output "$out/cursor-candidate-wayland.jsonl"
benchmarks/headless.sh wayland python3 -B benchmarks/native.py \
  "$app" "$candidate" --cycles 1 --graphics-repeats 5 --image-size 256 \
  --output "$out/kitty-candidate-wayland.jsonl"
benchmarks/headless.sh wayland python3 -B scripts/alpaca/benchmark.py \
  "$app" "$candidate" --trials 10 --blocks 128 --output "$out/throughput-wayland.jsonl"
benchmarks/headless.sh wayland python3 -B benchmarks/lifecycle.py \
  "$base" "$app" --workloads tab --cycles 100 --pairs 2 --output "$out/tab-100.jsonl"
python3 -B benchmarks/summarize-lifecycle.py "$out/tab-100.jsonl"
benchmarks/headless.sh wayland python3 -B benchmarks/lifecycle.py \
  "$app" "$app" --workloads tab --cycles 25 --pairs 2 \
  --candidate-arena-limit 2 --recovery 1 10 --output "$out/arena-25.jsonl"
for workload in split window; do
  benchmarks/headless.sh wayland python3 -B benchmarks/lifecycle.py \
    "$base" "$app" --workloads "$workload" --cycles 50 --pairs 1 \
    --recovery 1 10 30 --output "$out/$workload-50.jsonl"
done
benchmarks/headless.sh wayland strace -f -qq -e trace=ioctl -o "$out/ioctl.txt" \
  python3 -B benchmarks/lifecycle.py "$app" "$candidate" --workloads tab \
  --cycles 1 --pairs 1 --recovery 1 --output "$out/ioctl-lifecycle.jsonl"
```

Recovery uses absolute deadlines at 1, 10, 30, 60 and 120 seconds by
default. Raw samples include actual elapsed times. The renderer cursor
probe counts scheduler dispatches for threads present at both endpoints.
The counts approximate runnable activity. The host denied access to
`sched:sched_wakeup` without elevated permissions. CPU ticks use a
10 ms clock. PTY parser throughput and input protocol checks leave
physical key-to-pixel latency unmeasured.
