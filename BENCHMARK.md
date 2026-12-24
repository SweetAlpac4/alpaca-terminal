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

## M2 offline scrollback

The Rust harness replayed 131,072 synthetic lines into an 80×24 C VT
terminal with a 50,000,000-byte history limit. Each formatter processed
6,124,228 bytes of retained VT output, including styles. Twelve pairs ran
in alternating order for each of two starting states, once with resident
history and once after an explicit, completed compression pass. Every
trial started a fresh process. The benchmark compared the SDK's allocation
API with the same SDK's synchronous writer and a discard sink. Output was
never saved. Timing includes two history endpoint lookups, formatting and
allocation cleanup, after the pre-export memory sample. CPU totals include
the replay and any compression done before export.

Medians [minimum, maximum]. Memory values are MiB.

| History | Output path | Export ms | Process CPU ms | Peak sampled PSS | Peak sampled USS |
|---|---|---:|---:|---:|---:|
| Resident | Allocated | 42.60 [40.65, 46.82] | 284.43 [278.38, 293.25] | 54.67 [54.57, 54.68] | 54.65 [54.56, 54.66] |
| Resident | Streaming | 36.54 [34.90, 38.97] | 279.62 [275.64, 286.31] | 48.78 [48.77, 48.84] | 48.76 [48.76, 48.83] |
| Compressed | Allocated | 63.62 [61.03, 67.92] | 322.39 [316.82, 340.41] | 56.43 [55.57, 56.93] | 56.41 [55.55, 56.91] |
| Compressed | Streaming | 59.39 [56.35, 63.16] | 321.36 [315.64, 326.44] | 50.85 [50.25, 51.12] | 50.83 [50.23, 51.10] |

Resident runs started at about 48.46 MiB PSS. Compressed runs started at
about 3.66 MiB; their median sampled PSS increase was 52.76 MiB allocated
and 47.18 MiB streaming. The streaming callback avoided materializing the
full output. Both paths restored compressed pages. All invocations yielded
samples. Brief memory peaks may be missed. The system was running its normal
desktop and available RAM before each pair stayed at or above 3,205,604 KiB.
No renderer, PTY or file I/O was involved in the timed phase. The actual
GTK export already streams to a 4 KiB writer under a mutex, so this comparison
does not establish a latency or memory benefit over that application path.

[Resident raw runs](benchmarks/n100-20261222/scrollback-vt-uncompressed.jsonl)
and [compressed raw runs](benchmarks/n100-20261222/scrollback-vt-compressed.jsonl)
include per-trial CPU, PSS/USS, sample counts and hashes. Reproduce using the
[verified SDK procedure](tools/vt-harness/README.md#scrollback-experiment).

The [resident pilot](benchmarks/n100-20261222/scrollback-pilot-uncompressed.jsonl)
and [compressed pilot](benchmarks/n100-20261222/scrollback-pilot-compressed.jsonl)
used a prior build of the same benchmark workload. Lower available RAM
and broader timing variation coincided in that run. Compressed allocation
had a 133.08 ms maximum. The memory difference repeated in both series.

## M2 production Zig export reference

The verified alpha binary from b7c6862cc ran in Xvfb with its production
`write_scrollback_file:paste,vt` action. Each pair used separate profiles
with the same 79×21 PTY after startup, 50,000,000-byte scrollback limit
and synthetic input with UTF-8, wide characters, wraps and SGR. The
control consumed the action chord without exporting. Both trials followed it
with Ctrl+G and timed receipt of BEL in the synthetic PTY. Long trials used
90,000 input lines and short trials used 512. Resident trials disabled
compression in the isolated profile. Compressed trials used the existing
policy with a 1.5 second settling interval. The compressed and resident
idle long runs all produced the same 5,055,630 bytes and digest.

The clock starts before injection with xdotool. Completion is receipt of
the temporary file path in the PTY. The first-byte figure is the first
observation of a nonempty file, so it includes polling delay. It can lag
path receipt on short exports and cannot resolve their first-byte latency.
Memory peaks are sampled during the action window. CPU time comes from
terminal process ticks at 100 Hz. /proc per-thread dispatch counts are
available in the raw data. This host denied perf access, so actual wakeup
counts are unavailable. The release binary is stripped and this probe
does not identify the acquisition, release or individual waits on its
renderer mutex.

Medians [min, max], latency in ms and peak memory in MiB.

| Fixture | Pairs | Input control | Input during export | Export complete | Export peak PSS / USS |
|---|---:|---:|---:|---:|---:|
| Short, resident | 4 | 16.94 [12.03, 24.68] | 17.12 [15.18, 30.03] | 14.84 [11.23, 24.43] | 223.27 / 210.71 |
| Long, resident | 4 | 24.01 [19.90, 30.35] | 89.95 [80.04, 98.01] | 86.81 [75.68, 94.65] | 274.10 / 260.95 |
| Long, compressed | 2 | 25.04 [18.68, 31.40] | 110.02 [109.08, 110.96] | 109.10 [107.34, 110.85] | 274.02 / 260.91 |
| Long, compressed, active PTY | 4 | 33.92 [11.74, 74.10] | 108.59 [101.26, 153.28] | 103.75 [97.90, 143.26] | 273.65 / 260.51 |

Median first observation of a file byte on the three long fixtures was
21.45, 19.85 and 34.43 ms in table order. On active pairs, measured
throughput from load start to parser fence was 30.48 [16.74, 41.84]
MiB/s in controls and 18.31 [14.04, 18.69] MiB/s during export.
Each trial submitted the same additional workload. The exact captured
prefix varies with when export acquires the lock. Median process CPU
was 140 → 215 ms and median observed thread dispatches were 1,013 → 1,055
over the action and workload interval. These describe the production
action's impact versus no export. The window prototype fails fidelity
and has no equivalent application timing.

Long idle compression-enabled runs, medians in MiB:

| Sample | Control PSS / USS | Export PSS / USS |
|---|---:|---:|
| Before action | 225.59 / 212.51 | 226.90 / 213.79 |
| Action peak | 225.61 / 212.54 | 274.02 / 260.91 |
| 1 s | 230.63 / 217.56 | 231.95 / 218.85 |
| 5 s | 230.85 / 217.65 | 228.76 / 216.82 |
| 15 s | 230.77 / 217.65 | 229.08 / 216.84 |
| 30 s | 230.77 / 217.65 | 229.32 / 216.87 |
| 60 s | 226.76 / 213.64 | 229.54 / 216.71 |

The large working set mostly subsided within the first second of the
combined interaction. This process-level result does not identify which
pages were reclaimed or whether export alone scheduled an idle compression
pass. The controls also drift over time. Do not treat the remaining 60-second
difference from two pairs as a leak. The guard saw at least 2,778,716 KiB
available at trial boundaries. Sampling cadence depends on polling and
the cost of reading smaps_rollup.

[Raw reports](benchmarks/n100-20261222/m2-export) contain timing, samples,
hashes and setup failures. Reproduce with:

```sh
scripts/alpaca/x11.sh python3 -B benchmarks/export-action.py "$app" cold.jsonl \
  --rows 90000 --compressed --pairs 2 --recovery 1 5 15 30 60
```

The export file and profile are temporary. The harness retains sizes and
digests with no exported content. It exercises the input and output path
through the real GTK action, not a formatter substitute.

### Preserved Zig pages

An [offline N100 experiment](benchmarks/n100-20261222/m2-preserved)
reused the production Zig `ScreenFormatter`, its history selection and
4 KiB file writer. It compared that path with direct streaming via
`pagePreservingState` and with owned formatted bytes followed by file
writes after unlocking. The binary uses Zig 0.17.0 ReleaseFast, baseline
CPU, SIMD and Kitty disabled, and a private tmpfs file. The 90,000-line
fixture used 79×21 cells and a 50,000,000-byte history limit. There were
six alternating-order groups per history and load condition. The
compressed fixture had 123 compressed nodes before export.

All 72 long VT exports matched the verified GTK idle export at
5,055,630 bytes. Short and long plain and HTML exports matched across
the three paths and both starting states in 24 additional checks. The
initial colorless probe was 4,712 bytes shorter. Comparing both files
identified all 124 extra foreground/background OSC pairs. The final
probe uses the same colors and compares the entire output.

Medians [minimum, maximum] for idle VT exports, time in ms and PSS in
MiB above the pre-export sample. Retained memory is measured after one
second. The peak includes the first post-export reading and can miss
short allocations between samples.

| Initial history | Path | Mutex hold | CPU | Sampled peak PSS increase | Retained PSS |
|---|---|---:|---:|---:|---:|
| Resident | Production formatter | 38.03 [37.08, 38.97] | 38.02 [37.08, 38.91] | <0.01 | <0.01 |
| Resident | Preserved streaming | 38.07 [37.17, 40.02] | 38.05 [37.15, 39.94] | <0.01 | <0.01 |
| Resident | Staged | 38.47 [37.46, 46.55] | 39.45 [38.64, 45.88] | 4.63 [4.61, 4.83] | <0.01 |
| Compressed | Production formatter | 58.62 [58.23, 60.19] | 58.57 [58.15, 60.19] | 47.09 [47.09, 47.09] | 47.09 [47.09, 47.09] |
| Compressed | Preserved streaming | 58.29 [56.45, 62.54] | 58.06 [56.14, 62.54] | 0.39 [0.38, 0.39] | <0.01 |
| Compressed | Staged | 58.56 [56.52, 64.97] | 59.47 [57.78, 65.98] | 4.99 [4.88, 5.18] | <0.01 |

Compressed idle export throughput was 82.24, 82.71 and 80.25 MiB/s
respectively. Resident throughput was 126.75, 126.61 and 120.09 MiB/s.
With competing VT output enabled, its thread's median wait for the mutex
was 58.55, 58.04 and 56.13 ms on compressed history and 38.32, 38.93 and
38.52 ms on resident history. Median total process CPU during the
compressed export and competing replay was 61.19, 61.69 and 62.09 ms.
The competing thread parses terminal output under the test mutex and
can mutate the terminal while the staged file writer runs. GTK key
delivery, renderer scheduling and PTY throughput require a candidate
application build.

Preserved streaming substantially reduced memory after compressed
export in this process. It keeps disk writes under the mutex. Whole-output
staging added memory and CPU without a consistent gain in lock time.
Keep it out of the application. Preserved streaming remains a candidate
for guarded GTK comparisons of fidelity, memory recovery and input latency.

```sh
zig build -j1 --release=fast -Dcpu=baseline -Demit-lib-vt -Dsimd=false \
  -Dvt-features=-kitty-graphics bench-scrollback-export
python3 -B benchmarks/scrollback-export.py zig-out/bin/scrollback-export-bench long-vt.jsonl
python3 -B benchmarks/scrollback-export.py zig-out/bin/scrollback-export-bench formats.jsonl \
  --pairs 1 --rows 512 90000 --formats plain html --load idle
```

### Production action on the verified develop build

The [GTK rerun](benchmarks/n100-20261222/m2-preserved) used develop
`1c5641488b17acd20cd072a466a99230b0ebcbc0` in private Xvfb with the
same 90,000-line workload. Both compression-enabled cases ran three
alternating-order export/control pairs. Idle exports matched the earlier
alpha digest byte for byte at 5,055,630 bytes. The active trial exports
capture different prefixes as PTY writes and export contend for the lock.

| Production measurement | No export | Export |
|---|---:|---:|
| Idle input, ms | 21.38 [15.65, 49.59] | 119.69 [110.85, 122.97] |
| Idle sampled peak PSS, MiB | 227.25 [226.22, 227.27] | 273.36 [273.35, 274.39] |
| Active input, ms | 37.69 [31.96, 51.55] | 99.67 [97.16, 105.23] |
| Active PTY throughput, MiB/s | 32.32 [31.01, 38.21] | 21.54 [18.66, 22.49] |
| Active CPU, ms | 150 [120, 170] | 200 [200, 210] |

Median idle export completion was 116.51 ms. At one and five seconds
the idle export PSS was a median 5.04 MiB above the pre-export sample.
Controls also showed a median 5.04 MiB increase. These results establish
the cost of the production action on the current verified build. The
offline candidate timings cover the formatter and file writer and have
a separate measurement boundary.

### Native GTK preserved-page comparison

The reference is the verified develop artifact at `1c5641488`. Both
candidate artifacts build both GTK display backends. The isolated Xvfb
driver uses the production paste action and
the same fixture, fresh profile, display size, software GL settings and
filesystem for both executables. It alternates reference-first and
candidate-first pairs. The compression-enabled cases use a 1.5-second
settling interval with the normal application compressor.

The driver times from before xdotool injection to path receipt and to
the following Ctrl+G reply from the synthetic child. Input figures
include the injection helper and GTK event dispatch. Active append
throughput ends at the parser's cursor-report fence. The active
overwrite fixture exercises concurrent PTY parsing with fixed history
bytes. The active append fixture can capture different prefixes,
depending on where the mutex is acquired. Byte parity is required for
the idle and overwrite comparisons. The harness deletes each consumed
test export, checks private permissions, and verifies child exit.

The production reference executable has no lock probe. Lock timings use
the candidate executable in both `live` and `preserved` probe modes.
The probe measures just after acquisition to just before release and
logs after unlocking. The ordinary baseline/candidate runs leave the
probe off. CPU comes from terminal process ticks. Sampled PSS comes from
`smaps_rollup`. Incremental and retained PSS subtract that launch's
pre-export reading. Peaks can fall between samples. The p95 is the
nearest-rank observation and can coincide with the maximum in short
series.

```sh
bash benchmarks/run-native-export.sh VERIFIED_APP CANDIDATE_APP NEW_OUTPUT
python3 -B benchmarks/summarize-native-export.py NEW_OUTPUT
```

#### Rejected per-page mapping

The first GTK integration at `a1cbbd824` allocated and freed one
mapping per compressed page. Its [raw reports](benchmarks/n100-20261222/m2-native-per-page)
show a large memory reduction alongside a latency regression. Ten
compressed idle pairs showed median incremental peak PSS of 47.11 and
0.41 MiB (develop and first candidate). Median export completion was
104.76 and 192.28 ms. Median input latency was 106.36 and 197.96 ms.
The traced live/preserved comparison in the same executable held the
mutex for medians of 91.50 and 190.60 ms.

In twenty active append pairs, median input latency increased from
108.51 to 208.69 ms, and p95 increased from 119.82 to 238.74 ms.
Median PTY throughput fell from 19.59 to 11.21 MiB/s. This
implementation failed the responsiveness gate. The next candidate
reuses a single aligned mapping between compressed pages.

#### Reusable aligned mapping

The revised GTK artifact at `038b0421b` reuses one scratch mapping
while preserving the cold pages. [Raw reports](benchmarks/n100-20261222/m2-native-reused)
include the exact executable hashes, source provenance and resource
samples. The long idle VT fixtures matched develop byte for byte,
including all page-boundary color escapes. The selection HTML, resized
and pruned plain history, full screen, repeated actions, alternate-screen
empty-history behavior and the concurrent overwrite fixture passed.
Both injected failure modes left no partial file and accepted the
next PTY key. Two accelerated Wayland export pairs also matched bytes.

Each table cell gives reference → candidate. Memory is median MiB.
Timing is in ms. The input measurement is p50 / p95 / maximum.

| Idle history | Pairs | Peak PSS | Incremental peak PSS | Retained at 1 s | Export p50 | Input p50 / p95 / max | CPU p50 |
|---|---:|---:|---:|---:|---:|---|---:|
| Short resident | 8 | 227.70 → 227.49 | 0.03 → 0.03 | 5.04 → 5.03 | 17.32 → 11.93 | 21.98 / 35.39 / 35.39 → 15.87 / 33.24 / 33.24 | 40 → 40 |
| Short compressed | 8 | 228.47 → 228.00 | 0.41 → 0.03 | 5.03 → 5.03 | 17.59 → 17.85 | 23.00 / 38.27 / 38.27 → 21.99 / 29.52 / 29.52 | 40 → 40 |
| Long resident | 10 | 274.88 → 274.84 | 0.03 → 0.03 | 5.04 → 5.05 | 84.79 → 87.29 | 86.51 / 94.87 / 94.87 → 89.17 / 105.35 / 105.35 | 145 → 155 |
| Long compressed | 10 | 274.33 → 227.62 | 47.11 → 0.41 | 5.04 → 5.05 | 107.17 → 84.24 | 109.57 / 121.46 / 121.46 → 86.65 / 104.63 / 104.63 | 170 → 140 |

At five seconds, long compressed median retained PSS was 5.05 MiB
above pre-export for both builds. The largest memory difference is
the working set during cold export. Native Wayland comparisons have
different grid dimensions and use paced virtual keys. Their timings
are scoped to functional parity.

A fresh ten-pair resident rerun reversed the median input timing
difference, from 87.36 ms on develop to 85.62 ms on the candidate.
Combined across twenty resident pairs, input p50 / p95 / maximum
was 87.05 / 92.70 / 94.87 → 86.28 / 104.25 / 105.35 ms. The tail
increase in the executable comparison warrants separate inspection
from the cold-history result.

A twelve-pair control against develop used the revised executable's
live-page probe. Its maximum input time was 100.49 ms against
94.19 ms on develop. In twenty resident pairs using the same revised
binary in both modes, live → preserved input p50 / p95 / maximum was
80.40 / 98.09 / 109.61 → 77.03 / 89.80 / 91.54 ms. Lock holds were
65.88 / 78.17 / 85.97 → 62.12 / 76.29 / 76.43 ms. The isolated
formatter comparison favored preserved mode. Keep the longer observed
resident tail in view when assessing dedicated-host results.

In twenty active append pairs, median sampled peak PSS was 274.63 →
254.96 MiB, with incremental peaks of 47.11 → 26.82 MiB. Median
retained PSS at one second was 0.03 MiB above pre-export for both.
Median export completion was 101.83 → 89.92 ms. Input p50 / p95 /
maximum was 107.72 / 116.92 / 123.12 → 99.43 / 117.48 / 126.63 ms.
Median parser-fenced throughput was 20.46 → 21.38 MiB/s, with ranges
of 16.90–25.41 and 15.24–27.21 MiB/s. Median process CPU was 195 →
210 ms. The paired CPU delta had a 5 ms median and a −60 to +50 ms
range at 10 ms tick resolution. Ten pairs used more CPU on the
candidate, eight used less, and two tied.

Same-binary renderer mutex holds in eight alternating pairs per row.
Values are median [minimum, maximum] in ms.

| Long history | Live-page probe | Reusable preserved-page probe |
|---|---:|---:|
| Resident idle | 64.90 [45.60, 78.17] | 65.77 [54.38, 76.43] |
| Compressed idle | 88.21 [71.89, 101.69] | 68.50 [60.82, 79.27] |
| Compressed active | 83.16 [74.05, 91.70] | 68.15 [58.87, 73.68] |

The revised source clears the tested feature-branch gates. File creation,
final flush and path delivery already occur outside the mutex. The 4 KiB
writer's intermediate flushes stay inside it to preserve the capture.
These trials use tmpfs. Slow filesystem sinks and physical-session
latency remain follow-up work before broader promotion.

### Resident latency follow-up with CPU affinity

Rechecked both sealed archives and executable digests and enrolled
two fixed 24-pair series on the N100. The first compared develop
`1c5641488` to the retained `038b0421b` binary in its default mode.
The second used that instrumented binary for both live and preserved
mode. Each series used alternating launch order, fresh profiles,
private Xvfb, resident history and the same 90,000-row fixture.
Xvfb and the controller used CPUs 0–1. The app and its PTY child used
CPUs 2–3. The app mask was checked on each launch.

| Comparison | Baseline min / p50 / p95 / max (ms) | Candidate min / p50 / p95 / max (ms) | Paired median delta, 95% bootstrap interval (ms) | Candidate minus baseline p95, 95% bootstrap interval (ms) |
|---|---|---|---|---|
| Archive → archive | 57.97 / 87.55 / 96.83 / 101.52 | 65.40 / 85.75 / 99.36 / 100.35 | −5.77 [−11.73, +2.35] | +2.53 [−8.92, +6.90] |
| Same binary, live → preserved | 63.44 / 88.67 / 116.17 / 119.84 | 60.92 / 89.34 / 101.07 / 104.74 | −3.30 [−12.78, +6.48] | −15.09 [−21.80, +4.04] |

p95 uses nearest rank. The seeded bootstrap resamples 10,000 complete
pairs and gives descriptive intervals conditional on these observations.
A 24-pair sample and possible serial dependence limit tail inference.
The earlier 11.55 ms archive tail gap was larger than the 2.53 ms gap
observed here. Both intervals cross zero.

The laptop remained a shared desktop. Affinity constrains the test
processes while background tasks can still use those cores. CPU
governors remained `powersave`. Sampled package temperature was
58–71 °C for the archive series and 60–77 °C for the mode series.
Package throttle counters remained at zero and available memory stayed
at or above 2,964,040 KiB. Global I/O PSI `some avg10` was 62.05% at batch
start and 71.25% at batch end. These results narrow the discrepancy
under the recorded conditions. Dedicated-host tail validation remains open.
[Raw paired reports and host samples](benchmarks/n100-20261222/m2-promotion/resident)

### Slow and backpressured export writes

A private FUSE filesystem with a tmpfs backing directory handled only
the export destination. The fixture set direct I/O so each application
write waited for the filesystem response. The control used zero added
delay. The slow run added 2 ms to each write. Both ran the retained
app builds in private Xvfb with identical profiles and alternating
order. The FUSE daemon's memory is outside the application PSS.

| Fixture | Pairs | Incremental PSS, MiB | Export, ms | Mutex hold, ms | Input, ms | PTY throughput, MiB/s |
|---|---:|---|---|---|---|---|
| FUSE zero delay, overwrite | 4 | 47.11 → 0.41 | 221.56 → 214.69 | 195.76 → 188.03 | 228.00 → 223.99 | 7.99 → 7.88 |
| FUSE 2 ms/write, overwrite | 6 | 47.11 → 0.41 | 2813.26 → 2807.04 | 2777.04 → 2782.59 | 2816.48 → 2810.91 | 0.66 → 0.66 |
| FUSE 2 ms/write, append | 4 | 47.11 → 26.97 | 2851.75 → 2850.37 | unavailable → 2799.36 | 2855.78 → 2859.75 | 0.92 → 0.94 |

Entries are medians. Overwrite compares live → preserved within the
instrumented artifact and preserves the exported history bytes while
PTY parsing continues. Append compares develop → preserved and can
capture different prefixes. One append candidate reached 44.78 MiB/s
and completed the parser fence before the first file byte was observed.
It remains in the raw report. The other candidate append measurements
were 0.89–0.95 MiB/s. Delayed overwrite mutex ranges were
2757.43–2864.56 ms for live and 2753.78–2861.50 ms for preserved.
Median absolute peak PSS on the delayed overwrite run was 274.45 MiB
for live and 227.20 MiB for preserved.

All direct and delayed overwrite exports matched the verified
5,055,630-byte digest. On the delayed mount, a quit chord was sent
after 74,296 bytes on develop and 86,654 bytes on the candidate.
It took 3.04 and 2.94 seconds to close the processes. Both left a
complete matching result and both children exited. The GTK action
serializes quit behind export. The filesystem returned `EIO` or
`ECANCELED` at offset 66,036 in two trials each. Both result types
surfaced as writer failure, removed the incomplete export, and
accepted the following PTY key. The canceled-write fault models a
backend refusal. User-triggered cancellation of the synchronous
operation remains unavailable.

The delay dominated hold and input latency on both paths. Preserved
streaming retained its memory benefit under backpressure. The
artificial mount demonstrates an inherited responsiveness limit.
It leaves the prevalence of comparable latency on real filesystems
open. See the [promotion audit](docs/M2-PROMOTION.md) for bounded
alternatives and their tradeoffs.
[Raw reports and injected filesystem errors](benchmarks/n100-20261222/m2-promotion/slow)

#### Reproduce the follow-up

Use the exact retained executable pair above. From the repository root,
source the private-tool environment described in the handover. Run
these commands with `BENCH` set to the absolute feature checkout's
benchmark directory and a new `SCRATCH` path.

```sh
taskset -c 0,1 "$BENCH/../scripts/alpaca/x11.sh" python3 -B "$BENCH/export-action.py" \
  "$REFERENCE" "$SCRATCH/archive.jsonl" --candidate "$CANDIDATE" \
  --host-samples --app-cpus 2,3 --pairs 24 --recovery 0
taskset -c 0,1 "$BENCH/../scripts/alpaca/x11.sh" python3 -B "$BENCH/export-action.py" \
  "$CANDIDATE" "$SCRATCH/modes.jsonl" --candidate "$CANDIDATE" \
  --reference-probe live --probe preserved --host-samples --app-cpus 2,3 \
  --pairs 24 --pair-offset 1 --recovery 0
python3 -B "$BENCH/summarize-native-export.py" "$SCRATCH" --input-uncertainty
cc -std=c17 -O2 -Wall -Wextra -Werror -I"$FUSE_SDK/usr/include" \
  "$BENCH/slow-export-fs.c" -Wl,-l:libfuse3.so.4 -o "$SCRATCH/slow-export-fs"
bash "$BENCH/run-slow-export.sh" "$SCRATCH/slow-export-fs" \
  "$REFERENCE" "$CANDIDATE" "$SCRATCH/slow"
```

`FUSE_SDK` is the extraction root of Ubuntu's matching
`libfuse3-dev` package. This trial used version `3.18.2-1` and the
already installed runtime library and user mount helper. The driver
creates and unmounts its own disposable directories.

### M2 resident VT export follow-up

The [clean M2 study](docs/M2-PROMOTION.md#day-3-exact-source-follow-up)
had only 16 pairs. Its nearest-rank p95 was the maximum. In the slowest
candidate trial the PTY saw the path at 103.92 ms and Ctrl+G at 114.10 ms.
The median within-trial key minus path gap was 2.31 ms on the reference
and 2.41 ms on M2. The path includes key injection, GTK dispatch, file
creation, formatting, writes and PTY delivery. These timestamps alone
cannot attribute the difference to page preservation.

The candidate at `c0f15be0f` batches eight narrow nonzero ASCII cells
with a common active style in the VT formatter. The preserved reader
already borrows resident pages without allocating decode scratch.
Batching targets per-cell work under the existing lock on both live and
preserved pages. The 4 KiB writer and flush boundary are unchanged.

The harness at `79c9f28f0` also reports main-thread CPU time from the
first field of Linux task schedstat. Its window covers the scheduler
samples around the whole action, including event collection. It excludes
CPU used by other threads and can include work after PTY delivery.
Neither this counter nor the path timestamp measures mutex duration.
The paired bootstrap resamples whole pairs 10,000 times. Its p95 interval
is for candidate p95 minus reference p95 in milliseconds.

For each host and reference use a fresh directory, the verified executables
and the same harness. Run one application at a time in a private Xvfb
session. Each pair reverses the previous launch order. The 90,000-row
synthetic history uses 79 × 21 cells, VT output, a 50,000,000-byte
scrollback limit and disabled compression. Run the summary after both
sets finish.

```sh
for name in m2 develop
do
  ref="$OLD_M2"
  if [ "$name" = develop ]
  then
    ref="$ORIGINAL_DEVELOP"
  fi
  taskset -c 0,1 scripts/alpaca/x11.sh python3 -B benchmarks/export-action.py \
    "$ref" "$OUT/resident-$name.jsonl" --candidate "$CANDIDATE" \
    --host-samples --app-cpus 2,3 --pairs 24 --recovery 0
done
python3 -B benchmarks/summarize-native-export.py "$OUT" --input-uncertainty
```

The M2 comparator is `7d91a961c`. Only the shared formatter differs in
application source. The original study comparator `1c5641488` predates
the cursor scheduling merge. Both controls come from the earlier sealed
builds. The former has the same builder image and package inventory as
the new candidate. The latter predates the image update adding
`libxml2-utils`. Neither comparison tests integration with today's
`develop` at `c377e4b69`.

#### Builder results

[Raw EPYC data, manifest and provenance](benchmarks/epyc-20261224/m2-vt-runs)
come from an AMD EPYC 7763 Codespace with four logical CPUs, Ubuntu
26.04, Zig 0.17.0, release-fast, baseline CPU and both GTK backends.
Each row compares 24 alternating pairs on CPUs 2–3 with Xvfb and the
controller on CPUs 0–1. Values are reference → candidate, in ms. The
last column gives the paired 95% bootstrap interval for the difference
in input p95. Every history export matched the original 5,055,630 bytes
and SHA-256 `1b76a83dedc21d65a1424737c0400ecf444ace49c9f85afd7d8fbfebe99f8767`.

| Reference | Main CPU median | Path median | Input median | Input p95 | p95 difference interval |
|---|---|---|---|---|---|
| Clean M2 | 52.92 → 48.60 | 53.25 → 48.63 | 54.74 → 50.14 | 61.47 → 66.19 | −15.52 to +11.51 |
| Original develop | 52.95 → 48.48 | 53.00 → 48.77 | 54.45 → 50.11 | 58.11 → 53.56 | −15.42 to −1.44 |

Median paired input differences were −4.31 ms (interval −4.99 to
−4.10) and −4.45 ms (−5.11 to −3.97). In the direct M2 comparison,
the second slowest candidate trial (pair 5) accounted for p95. The
path arrived at 61.16 ms and the key followed 5.03 ms later. Trial
18 took 67.47 ms. Both included elevated main-thread CPU times
(55.70 and 59.16 ms). No observations were discarded. The smaller
median CPU cost is measurable here, but the direct comparison leaves
tail behavior uncertain. Host pressure readings span the launch and
cannot identify the cause of a particular stall.

#### N100 results

[Raw N100 observations](benchmarks/n100-20261224/m2-vt-runs) use the
same sealed binaries, synthetic workload, affinity and timing boundary
as the EPYC reports. The original develop reference ran first here.
This was a shared four-core Intel N100 on Ubuntu 26.04.1, using software
GL on a private Xvfb display. The N100 and builder samples are separate.

| Reference | Main CPU median | Path median | Input median | Input p95 | p95 difference interval |
|---|---|---|---|---|---|
| Original develop | 70.83 → 66.57 | 78.11 → 76.68 | 81.56 → 80.97 | 92.73 → 90.34 | −21.32 to +6.32 |
| Clean M2 | 66.88 → 63.65 | 83.57 → 75.22 | 88.38 → 79.65 | 100.13 → 101.08 | −19.67 to +37.51 |

All 96 resident observations matched the same Xvfb digest as the
builder. Median paired input differences were −0.61 ms (interval
−7.46 to +7.46) and −6.83 ms (−12.60 to +3.97). CPU package samples
ranged from 56 to 81 °C. Pre-launch I/O pressure (some, avg10)
ranged from 45.81 to 60.01%. The temporary shell wrapper was edited
during the first series and exited 127 after the Python benchmark
returned. Verified all 24 complete pairs, alternating order, both
executable hashes, CPU affinity, geometry and output digest before
including the file. The direct M2 series exited zero.

In the direct comparison the median key minus path gap rose from
2.84 to 4.79 ms. Candidate pair 9 determined p95 at 101.08 ms,
including 93.55 ms to path receipt. The maximum (pair 14) took
135.83 ms with the path at 120.27 ms and only 47.38 ms main-thread
CPU across the sampling window. The next trace needs to distinguish
runnable delay, filesystem waits, lock acquisition and PTY delivery.
These measurements do not establish that one of them caused the tail.
The candidate still lacks convincing evidence of resident p95 parity.

For the compressed check, use the original develop comparator and
`benchmarks/headless.sh wayland` in place of the Xvfb wrapper, omit
affinity and host sampling, and pass `--compressed --pairs 2 --recovery 0`.
The runtime memory guard stopped the series between pairs. Once capacity
returned, the second pair used `--pairs 1 --pair-offset 1` and a new
output file. The 127 × 37 exports matched at 6,348,390 bytes. Sampled
peak PSS growth was 47.09 MiB in each reference run and 0.38 and
0.36 MiB in the candidate (median 0.37 MiB). This small check reproduces
the earlier preserved-page behavior. It cannot isolate an ASCII batching
effect on memory.
