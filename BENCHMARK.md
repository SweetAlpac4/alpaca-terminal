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
PATH and uses libc, libgcc_s and the system loader. The published alpha.1 archive
uses the Python helper by default. Both helpers completed every measured
operation and all 80 injected interruption or error cases recovered. These
measurements describe the optional registration process only.

[Raw paired samples](benchmarks/n100-20261222/registration.jsonl)
include artifact hashes, resource samples and per-process memory data.
Reproduce with `python3 -B benchmarks/registration-timing.py RUST PREVIOUS CURRENT NEW_OUTPUT --work SCRATCH`.
Put SCRATCH on the same filesystem for both candidates.

## Day 3 session 2

### Isolated cursor build

The guarded build tested `9515f5c204bc08b719e96b064037dc8379ab8239`
from develop `1c5641488`. The runtime executable SHA-256 is
`b8aa2c9fac2159e1bc1700b65b1459a2fd155c12a45a05a25f31a5a269db583d`.
The build includes cursor scheduling only. OpenGL texture reuse and the
original [Day 3 evidence](https://github.com/SweetAlpac4/alpaca-terminal/blob/d401bf7db/BENCHMARK.md#day-3-runtime-lifecycle)
are retained on the original performance branch.

The renderer thread owns the libxev timer and both completion records.
It arms the 600 ms interval after rendering an eligible viewport
snapshot. A queued expiration checks visibility, focus and the last
rendered state before changing phase. Only the render path arms the
next expiration. When a mode or focus update restores eligibility,
the renderer draws the visible phase and rearms. A reset of an active
timer uses libxev's cancellation completion. Surface teardown joins
the renderer before releasing its loop and timers.

The N100 used the same private Intel Sway compositor and the existing
scratch shader cache. Two alternating pairs on each backend measured
three-second plateaus after checking real cursor pixels.

| Backend and state | Develop dispatches | Cursor build dispatches | Develop renderer CPU ms | Cursor build renderer CPU ms |
|---|---:|---:|---:|---:|
| Wayland steady | 10 | 0 | 2.99 [2.56, 3.43] | 0 |
| Wayland hidden | 10 | 0 | 2.71 [2.59, 2.82] | 0 |
| XWayland steady | 10 | 0 | 3.48 [3.42, 3.54] | 0 |
| XWayland hidden | 10 | 0 | 2.94 [2.83, 3.05] | 0 |

Blinking and workspace restoration showed both cursor phases. The
process continued to service unrelated work, including termios.
Scheduler dispatches and renderer thread CPU time came from
`/proc/PID/task/TID/schedstat`. Whole-process CPU ticks are reported
separately and have 10 ms granularity.

The earlier matched five-second trials on the same binaries measured
16 [16, 18] Ghostty dispatches on Wayland and 17 [17, 19] on XWayland
across steady and hidden samples. Those results provide historical
context for the shorter standalone runs. [Wayland baseline](https://github.com/SweetAlpac4/alpaca-terminal/blob/d401bf7db/benchmarks/n100-20261223/cursor-wayland.jsonl)
[XWayland baseline](https://github.com/SweetAlpac4/alpaca-terminal/blob/d401bf7db/benchmarks/n100-20261223/cursor-xwayland.jsonl)

Two alternating pairs per backend verified PTY routing when a tab
closed and split focus moved. Time from launching the local injector
to the child reading one byte was 10.37 [4.27, 16.77] → 8.68
[4.68, 16.31] ms on Wayland and 12.12 [7.04, 19.44] → 13.33
[6.66, 24.94] ms on XWayland. Each binary contributed 32 keys per
backend. These small samples include injector process startup and
do not measure physical input-to-pixel latency.

The initial PTY replay used 10.125 MiB of output per launch and eight
alternating pairs per backend. The table covers seven warm pairs.
Startup ends at the PTY child's ready response.

| Backend and metric | Develop | Cursor build |
|---|---:|---:|
| Wayland startup ms | 368.69 [361.60, 380.34] | 367.74 [360.41, 384.76] |
| Wayland output MiB/s | 57.68 [54.10, 64.76] | 55.62 [46.32, 67.09] |
| Wayland idle PSS MiB | 74.97 [74.86, 75.06] | 71.65 [71.54, 71.73] |
| XWayland startup ms | 440.15 [423.10, 453.96] | 445.18 [425.70, 464.98] |
| XWayland output MiB/s | 58.39 [50.91, 64.52] | 61.08 [57.18, 66.47] |
| XWayland idle PSS MiB | 75.36 [75.30, 75.49] | 72.04 [71.80, 72.14] |

Paired bootstrap intervals crossed zero for both startup and output.
The Wayland output interval was [−6.43, +2.67] MiB/s. The three-second
whole-process idle medians were 0.33% of one core on Wayland and
0.67% → 0.33% on XWayland. These intervals are too short to attribute a
whole-process CPU change to cursor scheduling.

To follow up the Wayland first-burst result, four alternating pairs
each emitted six 10.125 MiB batches per launch. The median of the
per-launch medians was 59.51 [56.89, 61.39] MiB/s on develop and
60.15 [58.36, 61.53] MiB/s on the candidate. The paired median was
+0.64 MiB/s with a paired range of [−1.24, +2.84]. One late candidate
batch dropped to 38.53 MiB/s during elevated system-wide I/O pressure.
The sustained replay did not reproduce the first-burst slowdown.

In three warm Wayland pairs with pinned Ghostty, startup medians were
370.36 → 364.14 ms. First-burst output medians were
60.37 → 56.48 MiB/s and paired differences ranged from −5.04 to
+1.65 MiB/s. Idle PSS was 71.46 → 71.65 MiB. The measurements establish
neither a throughput advantage nor an overall RAM reduction against
Ghostty. The observed scheduler savings apply to the renderer thread
under the steady and hidden cursor workloads.

Raw samples, binary hashes and commands are in the
[session 2 evidence](benchmarks/n100-20261223-session2).

### M2 promotion gate

The exact clean artifact at `7d91a961c` passed export parity, file-limit
failure cleanup, and FUSE error and cancellation cleanup. Wayland peak
incremental PSS for compressed history was 47.09 → 0.37 MiB. The
inherited slow-writer quit delay remained about 2.99 seconds on both
builds. In the 16-pair resident series, median export time was
78.88 → 82.33 ms and empirical p95 key delivery was
95.41 → 114.10 ms. The paired bootstrap interval for the p95
difference was [+1.69, +24.86] ms. At 16 pairs the empirical p95 is
the largest observed sample. Resident-tail non-regression remains the
promotion gate. [M2 report and raw evidence](https://github.com/SweetAlpac4/alpaca-terminal/blob/1127515da/docs/M2-PROMOTION.md)

### Window retention follow-up

The prior warm 50-cycle Wayland window runs retained 39.93 MiB on
Ghostty and 36.70 MiB on develop. Secondary malloc-heap-layout
mappings accounted for 30.67 and 27.45 MiB of that growth. The main
heap accounted for another 9.53 and 9.46 MiB. Both builds had one
fewer FD and two fewer threads than at their startup samples. Heap
residency describes pages held by the allocator and can include
live allocations as well as reusable capacity.

Each new GTK toplevel owns a GDK surface and a GSK presentation
renderer. A tab or split can reuse its window's presentation path.
An Alpaca window disposes its template, config and tab bindings.
Its finalize method releases the per-window Wayland decoration,
blur and slide state. Unrealizing a terminal widget disconnects
scale notifications and releases its GDK texture. Each terminal
surface joins its renderer and I/O workers, releases graphics
resources and its per-surface EGL context, and drops the shared
font-grid reference. The app holds the shared device until app
deinitialization. GTK and Mesa can retain internal heap capacity
after the application-visible objects go away.

A bounded native Wayland probe traced three window cycles and three tab
cycles on each executable. Observed live application windows and
terminal widgets returned to one each. Observed GDK toplevels, GSK
renderers and public EGL contexts likewise returned to one each.
Observed DMA-BUF texture counts returned to or below the startup count.
Only the window workload constructed additional GDK toplevels and GSK
renderers. In the window workload, 10-second retained PSS was 14.12 MiB
on Ghostty and 12.85 MiB on develop. App-visible i915 system residency
separately rose by 44.56 and 59.04 MiB. The short trace measures public
object lifetimes and cannot account for every Mesa or GTK allocation
or buffer reference. The longer mapping data and earlier arena
experiment support allocator retention as a contributor. The trace
does not identify a production ownership defect or a justified fix.
Global arena caps, forced trimming and cleanup timers were excluded.

## Packaged launcher rehearsal

On 2026-12-26, the N100 ran Ubuntu 26.04.1, Python 3.14.4, Rust 1.99.1
and desktop-file-utils 0.28 on local ext4. Each comparison alternated
AB/BA over 12 pairs, with fresh HOME and XDG roots, no cache flush or
CPU pinning. The release alpha.1 and verified cursor build were the two
prefixes. The helper and runtime hashes are in the
[raw samples](benchmarks/n100-20261226-launcher/pairs.jsonl).
Values are medians [min–max]. Differences are Python minus Rust per
pair. A positive time difference favors Rust.

| Registration only | Python | Rust | Paired difference |
|---|---:|---:|---:|
| First wall ms | 102.66 [91.49–121.51] | 29.43 [26.46–33.11] | 74.16 [64.01–91.99] |
| First CPU ms | 79.23 [67.45–91.63] | 6.22 [4.38–9.77] | 72.95 [62.84–85.33] |
| First removal wall ms | 80.53 [72.68–90.09] | 14.20 [12.20–15.44] | 66.32 [60.48–75.50] |
| First removal CPU ms | 67.98 [60.85–76.36] | 2.47 [1.22–3.42] | 65.63 [59.63–73.86] |
| Warm wall ms | 99.62 [93.03–119.54] | 31.55 [28.18–32.64] | 67.91 [61.36–86.90] |
| Warm CPU ms | 74.53 [69.87–92.05] | 7.90 [5.55–8.98] | 67.17 [60.98–85.16] |
| Warm USS KiB | 8780.00 [8776.00–8792.00] | 512.00 [504.00–540.00] | 8268.00 [8236.00–8280.00] |
| Warm PSS KiB | 9513.50 [9502.00–9536.00] | 525.00 [517.00–553.00] | 8988.50 [8955.00–9011.00] |
| Replace wall ms | 177.11 [169.05–198.65] | 44.98 [42.37–47.73] | 132.30 [121.77–156.19] |
| Replace CPU ms | 139.54 [134.39–161.53] | 10.34 [7.37–12.67] | 129.51 [123.69–154.16] |
| Rollback wall ms | 181.70 [164.17–208.87] | 46.31 [43.08–53.51] | 137.28 [117.77–162.64] |
| Rollback CPU ms | 143.94 [129.39–161.76] | 10.99 [8.12–14.97] | 134.04 [118.02–150.50] |
| Final removal wall ms | 79.61 [74.06–85.61] | 14.89 [13.81–16.93] | 64.58 [58.80–70.56] |
| Final removal CPU ms | 66.90 [62.04–73.22] | 2.76 [2.06–3.52] | 63.83 [58.92–70.50] |

First means a new profile. Warm follows first removal. Replace and
rollback each sum an uninstall and an install. CPU comes from wait4 and
includes the validator. Peak sampled helper-only memory uses smaps_rollup
and sums private pages for USS. All 192 operations yielded samples.
Short peaks can be missed. The native binary adds 426,760 bytes
(205,535 gzip level 9) alongside 7,010 bytes of Python (2,334 gzip).
This excludes interpreter and license costs.

Both paths were slower than the earlier pilot. A [same-session control](benchmarks/n100-20261226-launcher/control.jsonl)
compared each helper against its pre-change build from c377e4b69 using
the same two prefixes and 12 alternating pairs per language. Warm Rust
measured 29.24 → 29.73 ms and Python 100.43 → 98.72 ms. The older
helpers also showed higher wall times than in December 22's runs.
The cause of that shift remains open. Cross-session results alone
cannot attribute it to the new checks.

### Fresh local installation

This [separate trial](benchmarks/n100-20261226-launcher/timed.jsonl)
used the same 22,819,318-byte [rehearsal archive](benchmarks/n100-20261226-launcher/SHA256SUMS)
for both helpers. Time starts with reading and hashing the app archive
and ends when registration returns. It includes tar extraction and
checking the internal file manifest. Download, optional external notices,
directory setup, starting the terminal and cleanup are excluded.
Blocking waits avoid timeout polling in the timed section. Totals are
measured for each operation and need not equal the sum of the medians.

| Wall time in ms | Python | Rust | Paired difference |
|---|---:|---:|---:|
| Archive digest | 13.92 [12.46–19.61] | 13.47 [12.51–19.10] | 0.44 [-5.08–6.30] |
| Extraction | 185.80 [175.62–196.88] | 180.03 [166.62–194.03] | 4.13 [-9.60–22.73] |
| File checks | 30.88 [28.77–32.73] | 29.71 [28.52–32.88] | 1.08 [-1.49–4.17] |
| Registration | 95.46 [88.06–116.05] | 30.76 [27.38–31.98] | 64.80 [59.09–85.76] |
| Local total | 325.64 [312.05–347.33] | 257.63 [239.63–271.68] | 72.79 [55.28–87.96] |

The measured local difference applies to this archive and host. No
terminal startup, rendering, overall memory or download benefit follows.

Reproduce from the repository root using verified inputs. Put OUT on a
local ext4 volume, use a new empty directory and supply the expected
digest independently. CURRENT is the extracted app directory. PREVIOUS
is an intact alpha.1 prefix. Run without other workloads.

```sh
set -eu
python3 -B benchmarks/registration-timing.py "$CURRENT/alpaca-launcher" "$PREVIOUS" "$CURRENT" "$OUT/pairs.jsonl" --work "$OUT"
python3 -B benchmarks/registration-install.py "$ARCHIVE" "$APP_SHA" "$OUT/timed.jsonl"
python3 -B benchmarks/registration-failures.py "$CURRENT/alpaca-launcher" --legacy "$PREVIOUS/desktop.py"
```

## ALpy registration and local installation

On 2026-12-26 the N100 ran the [tested PR 6 tree](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/51940842669)
at merge revision `1d6d7fd39` with the same source tree as `5bfa3aebb`.
The development package retains the previous version string. These
[local hashes](benchmarks/n100-20261226-launcher/alpy/SHA256SUMS) describe
test files only. Two local stages from the same CI inputs and Rust 1.99.1
matched byte for byte. The independent GitHub packaging job produced
different archives. Reproducibility across builders is unproven.

Used Python 3.14.4 and the packaged native helper on Ubuntu 26.04.1
x86-64, ext4 and desktop-file-utils 0.28. The Python script in the
checkout matched the packaged bytes. Two distinct extractions of the
same ALpy archive keep the two-link layout constant for both directions
of the prefix switch. Separate acceptance tests switch from alpha.1.
Run the reproduction commands above with two fresh ALpy paths for
the timing trial. Use the real alpha.1 script for the legacy check.

Both trials alternated Python-first and Rust-first for 12 pairs in
temporary profiles. Each measured operation had an independent
postcondition check outside the interval. No cache flush or CPU pinning.
The [registration samples](benchmarks/n100-20261226-launcher/alpy/pairs.jsonl)
use the wait4 and smaps method above. All 192 operations yielded memory
samples. First means an empty profile, warm follows first removal.
Replacement and rollback each include removal and registration.
Values are medians [min–max]. Differences are paired Python minus Rust.

| Registration | Python | Rust | Paired difference |
|---|---:|---:|---:|
| First wall ms | 118.45 [99.67–152.72] | 42.20 [35.19–47.84] | 76.48 [64.48–110.83] |
| First CPU ms | 81.99 [69.43–116.84] | 6.74 [4.70–11.08] | 75.67 [64.73–106.79] |
| First removal wall ms | 101.57 [81.71–134.07] | 21.10 [19.29–24.07] | 80.75 [60.28–111.19] |
| First removal CPU ms | 79.95 [63.07–91.69] | 2.63 [1.54–3.27] | 77.89 [60.46–89.24] |
| Warm wall ms | 110.75 [106.25–161.37] | 39.60 [35.40–51.21] | 70.66 [58.05–123.76] |
| Warm CPU ms | 79.35 [74.14–95.11] | 8.90 [5.67–11.34] | 69.72 [63.59–86.21] |
| Warm USS KiB | 8792.00 [8788.00–8796.00] | 516.00 [508.00–524.00] | 8276.00 [8264.00–8284.00] |
| Warm PSS KiB | 9622.50 [9529.00–9640.00] | 528.50 [520.00–537.00] | 9096.50 [9000.00–9120.00] |
| Replace wall ms | 211.06 [189.19–306.20] | 61.25 [56.19–64.03] | 150.51 [130.60–242.17] |
| Replace CPU ms | 157.85 [137.51–173.86] | 10.81 [5.55–13.55] | 146.73 [128.21–162.23] |
| Rollback wall ms | 213.58 [198.54–440.99] | 60.31 [55.04–64.80] | 152.41 [137.07–384.85] |
| Rollback CPU ms | 161.58 [144.61–177.51] | 10.92 [6.26–14.12] | 149.27 [132.93–170.09] |
| Final removal wall ms | 93.53 [85.07–151.63] | 21.74 [20.89–40.17] | 69.14 [57.70–130.06] |
| Final removal CPU ms | 71.33 [66.39–80.90] | 2.87 [1.93–3.40] | 68.65 [63.00–78.18] |

The [separate installation trial](benchmarks/n100-20261226-launcher/alpy/timed.jsonl)
starts with SHA-256 verification of the same 24,524,457-byte local archive
and ends at registration. It includes extraction and file checks, excludes
download, terminal startup, profile creation and cleanup, and uses
blocking waits. Phase medians are independent.

| Local wall time in ms | Python | Rust | Paired difference |
|---|---:|---:|---:|
| Archive digest | 14.04 [13.46–20.59] | 14.73 [14.01–20.23] | -0.99 [-5.59–5.68] |
| Extraction | 188.39 [183.53–213.61] | 184.92 [180.78–187.77] | 4.49 [-1.20–29.54] |
| File checks | 32.06 [30.92–36.81] | 32.62 [31.38–35.91] | -0.52 [-3.49–2.34] |
| Registration | 108.85 [97.79–125.61] | 39.12 [37.44–40.30] | 69.42 [57.49–88.17] |
| Local total | 342.79 [325.75–389.67] | 272.29 [265.43–277.85] | 74.02 [54.39–115.63] |

The packaged native helper added 429,432 bytes (207,066 at gzip level 9).
Python recovery used 7,462 bytes (2,481 compressed). Neither figure
includes notices or an interpreter. Both paths took longer here than
in the earlier single-command trial. Each new registration publishes and
syncs another link. The trials also differ in load and prefix contents.
Do not attribute the whole difference between sessions to that extra
operation. The paired results support a faster registration choice on
this machine. They cannot establish a download, startup or terminal
throughput benefit.

## Integrated development build at 38ec65998

[Linux run 51944232583](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/51944232583)
built this exact commit. Staging the authenticated inputs twice with
Rust 1.99.1 yielded the same [checksums](benchmarks/n100-20261226-launcher/develop/SHA256SUMS)
on the N100. The binary and both helpers matched the earlier PR 6
files byte for byte. The new 24,536,144-byte archive includes the
expanded notices and guide. The independent hosted staging check
passed with different checksums. No public package was produced.

Using the same procedures, [12 alternating registration pairs](benchmarks/n100-20261226-launcher/develop/pairs.jsonl)
and a [separate 12-pair archive trial](benchmarks/n100-20261226-launcher/develop/timed.jsonl)
produced the following medians [min–max]. Each switch uses two real
extractions of the same archive. The Python and Rust paths run against
the same files. Missing and edited links fail the correctness checks
outside the measured interval. The last column is the distribution of
paired differences.

| Registration | Python | Rust | Python minus Rust |
|---|---:|---:|---:|
| First wall ms | 82.88 [73.91–96.98] | 10.77 [9.10–16.18] | 69.55 [64.09–81.91] |
| First CPU ms | 74.90 [66.64–84.24] | 5.01 [3.29–9.39] | 68.54 [62.28–76.54] |
| First removal wall ms | 71.47 [65.76–88.81] | 5.22 [4.12–6.90] | 66.60 [60.27–83.80] |
| First removal CPU ms | 66.72 [61.69–83.85] | 1.91 [1.15–3.19] | 64.99 [59.88–82.40] |
| Warm wall ms | 80.87 [69.98–98.89] | 12.68 [9.04–24.90] | 68.96 [52.98–79.39] |
| Warm CPU ms | 74.25 [63.40–91.71] | 6.94 [3.53–12.10] | 68.12 [56.03–82.13] |
| Warm USS KiB | 8786.00 [8776.00–8800.00] | 516.00 [504.00–520.00] | 8270.00 [8260.00–8284.00] |
| Warm PSS KiB | 9620.50 [9603.00–9639.00] | 528.00 [516.00–532.00] | 9091.50 [9072.00–9118.00] |
| Replace wall ms | 157.14 [143.01–167.37] | 17.19 [13.46–22.45] | 141.51 [123.40–152.59] |
| Replace CPU ms | 145.86 [132.05–154.98] | 8.28 [4.92–10.53] | 138.28 [121.85–149.18] |
| Rollback wall ms | 156.96 [141.07–164.35] | 18.99 [14.44–26.77] | 134.73 [121.56–148.44] |
| Rollback CPU ms | 145.18 [130.23–151.43] | 9.81 [5.83–13.50] | 133.44 [120.03–145.48] |
| Final removal wall ms | 74.69 [66.94–103.69] | 5.49 [4.37–7.47] | 69.35 [61.93–97.92] |
| Final removal CPU ms | 70.02 [63.08–91.36] | 2.11 [1.30–3.42] | 68.15 [61.36–89.05] |

| Local wall time in ms | Python | Rust | Python minus Rust |
|---|---:|---:|---:|
| Archive digest | 14.53 [13.91–16.35] | 14.58 [13.75–15.75] | 0.10 [-1.51–1.56] |
| Extraction | 186.73 [180.36–199.37] | 187.16 [182.84–191.46] | -0.13 [-6.24–11.96] |
| File checks | 32.60 [31.30–38.47] | 33.66 [31.22–36.35] | -1.22 [-4.13–6.12] |
| Registration | 77.78 [70.43–88.82] | 13.85 [10.82–234.49] | 63.34 [-164.06–74.91] |
| Local total | 312.18 [302.75–332.64] | 251.34 [241.33–467.15] | 66.11 [-164.40–81.10] |

The warm medians differ substantially across sessions with identical
executables. Median warm wall time minus process-tree CPU time fell
from 31.76 to 6.99 ms for Python and from 30.73 to 6.07 ms for Rust.
One-minute load averages also differed, with medians of 1.78 and 1.21.
These observations do not isolate a cause. Both sessions show a similar
median paired difference in warm wall time, 70.66 and 68.96 ms.

In pair 10 of the integrated archive trial the native helper ran first
and registration took 234.49 ms. This made that complete local install
slower than its Python partner. The observation remains in the sample.

A [24-pair follow-up](benchmarks/n100-20261226-launcher/develop/repeat.jsonl)
used the same archive and timing script with `--pairs 24` after runtime
testing completed. The delay did not recur. Each native registration
finished in 10.99–15.62 ms. All 24 native totals were below their Python
partners. The cause of the earlier delay remains unknown. These two
sets are kept separate.

| Follow-up wall ms | Python | Rust | Python minus Rust |
|---|---:|---:|---:|
| Archive digest | 14.53 [13.39–15.90] | 14.31 [13.62–15.53] | 0.31 [-1.27–1.95] |
| Extraction | 185.46 [180.96–195.10] | 186.14 [181.51–193.18] | -1.69 [-8.35–10.48] |
| File checks | 32.67 [30.43–35.89] | 33.05 [31.23–38.07] | -0.09 [-5.06–2.10] |
| Registration | 75.24 [69.41–82.22] | 14.22 [10.99–15.62] | 61.08 [55.13–68.72] |
| Local total | 310.09 [298.01–317.45] | 247.88 [242.46–254.41] | 61.38 [51.96–71.54] |
