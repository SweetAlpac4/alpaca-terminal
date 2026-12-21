# Linux performance baseline

**No performance claim or release sign-off.** These measurements compare
development binaries on one N100 using a software-rendered X11 display.
They isolate several costs but cannot establish desktop GPU parity.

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
