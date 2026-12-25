# Project Theseus roadmap

Milestones are gates, not a calendar. Status and evidence live in
[DEVLOG](docs/DEVLOG.md), [COMPATIBILITY](COMPATIBILITY.md) and
[BENCHMARK](BENCHMARK.md). The application and Ghostty versions are independent.

## Foundation

1. Preserve the exact stable Git ancestry and notices. Record the C and Zig
   boundaries in ARCHITECTURE.md. Run untouched upstream with isolated XDG
   paths. Roll back by checking out the pinned upstream in another worktree.
2. Establish the Linux identity without changing VT, fonts, PTY or rendering.
   Prove side-by-side launch, config isolation, rendering, interactions,
   termination and characterize performance. Keep the private prefix removable.
   Revert the identity commit for a failed gate. Apply the milestone gates below.

## Candidates after Phase 1

The Linux alpha shipped at b7c6862cc. The first isolated Rust harness
passed on ba2763512 after that release. The optional launcher pilot runs
outside the terminal process.
Every experiment needs an owner, a baseline, a failure test and an off switch.
Order favors actionable evidence at low risk.

| Rank | Boundary | Work | Coupling | Regression risk | Benefit to test | Upkeep |
|---|---|---|---|---|---|---|
| 1 | Out-of-process VT transcript checker over the C API | Low–medium | Low | Low | Catch ABI drift and divergent terminal state before shipping | Low |
| 2 | Read-only terminal inspection and export | Medium | Medium | Low–medium | Reduce copies or peak memory on long captures | Medium |
| 3 | Input adapter using key and mouse encoders | Medium | Medium | High | Measured event cost and regression coverage for IME, modifiers, mouse modes | Medium |
| 4 | Window, tabs and split controller | High | High | High | Per-surface PSS, cleanup and focus latency | High |
| 5 | PTY and child supervision | High | High | Very high | Prove lower wakeups or more reliable cleanup | High |
| 6 | Rendering, font and graphics ownership | Very high | Very high | Very high | Frame latency and GPU residency without fidelity loss | Very high |

### Alpaca Recall

The Linux GTK preview pairs explicitly wrapped, non-interactive Zsh
executions with private output streams. The first milestone covers
in-pane search and clipboard retrieval with capture off by default.
Before promotion, verify attribution through both desktop backends and
pane teardown, and measure the feature-disabled build and high-volume
capture on the N100. Keep broad capture and persistence outside this
milestone until their attribution and privacy contracts can be tested.

### M1 — Opt-in Rust conformance tool

[Implemented subset](tools/vt-harness/README.md) covers the six-function
boundary, cursor, resize and reply comparison. Expand only where a fixture
can detect a real compatibility risk. The following is the broader target.

Build the pinned VT library and compare its schema, installed headers and
symbols. Generate or hand-declare only the functions used, with a C fixture
checking size, alignment, enum width and signatures on each supported target.
Pin the header, library revision, feature flags and compiler in CI. Reject an
incompatible ABI before use. Never infer it from the application version.

Wrap owning handles in one Drop owner per successful allocation. Tie borrowed
strings, rows, cells and iterators to the owner and invalidate before mutation.
Copy ephemeral callback data. Keep callback contexts alive until unregistered.
Default to thread confinement (!Send and !Sync), prevent reentrancy and
unwinding across C, translate every result into typed errors and release
partial allocations on failure. Test allocation failures, truncated inputs,
invalid UTF-8, resizes, mode transitions, feature mismatches and teardown.

Replay deterministic byte streams against independent Zig fixtures and compare
cells, widths, cursor, attributes and replies. Require a failing negative
fixture, no leaks and zero runtime cost in the shipping terminal. Drop the CI
job and crate if coverage does not justify maintenance.

### M2 — Read-only export and input experiments

Start in the checker. Snapshot only dirty data within the API's validity window.
Compare output fidelity and bytes copied against upstream. Replay key releases,
compose, paste, mouse capture and Kitty negotiation through both paths. Gate on
byte-equivalent replies, unchanged latency and a demonstrated benefit. Keep
native paths selectable and discard any adapter that fails.

The clean compressed export candidate at `7d91a961c` reproduced the
peak-memory benefit and passed output parity and writer-failure cleanup.
Resident export input-tail performance remains the integration gate.
The [promotion report](https://github.com/SweetAlpac4/alpaca-terminal/blob/1127515da/docs/M2-PROMOTION.md)
records the exact artifact, measurements and inherited synchronous stall.

### M3 — Native frontend feasibility

First obtain a supported Linux surface boundary or explicitly cost a narrow
Zig adapter. A VT parser alone cannot host a Ghostty window. Prototype in a
separate executable. Keep the GTK main context responsible for windows,
clipboard, accessibility, focus, IME, tabs and splits. Continue to use the
upstream config parser with explicit ownership for reload snapshots. Preserve
the PTY event loop, signal handling, process groups and write backpressure.

Drive presentation by damage and frame callbacks. One render context owns
GPU textures, font caches and fences. Transfer bounded snapshots and explicit
retirement signals across threads. Test Wayland fractional scaling, X11,
surface loss, suspend, multi-window teardown, selection, ligatures and Kitty
pixels. Require the entire compatibility matrix and paired performance gate
before any promotion. Retain the GTK executable as rollback. Defer later
ownership changes unless a measured problem warrants a separate proposal.

### Runtime follow-up

Day 3 validated cursor scheduling independently of texture reuse. Continue
paired input and frame timing on supported desktops. Keep same-size OpenGL
texture reuse on its experimental branch until isolated graphics measurements
show a reproducible benefit. The window trace balanced observed GTK, GDK, GSK
and EGL lifetimes. Heap and graphics residency remain open for attribution
before further ownership changes. [Runtime evidence](BENCHMARK.md#day-3-session-2)

## Promotion milestones

- **Alpha** validates the Linux application, core behavior, independent
  installation and identity, coexistence, CI, distribution terms, archive
  integrity and an honest limitations list. Any known critical functional,
  security or data loss regression stops promotion.
- **Beta** completes the daily workflow and desktop matrix, including
  physical display coverage. Characterize latency and memory, investigate
  retention and resolve confirmed leaks. Run extended stability trials.
- **Stable** requires comprehensive supported-platform evidence, long-term
  stability, mature upgrades and rollback, sustained regression coverage
  and documented upstream maintenance commitments.

Keep [prior results](BENCHMARK.md) and the [desktop checklist](COMPATIBILITY.md#manual-acceptance-checklist)
as beta work. The [release procedure](docs/RELEASING.md) defines the checks.

## First production candidate

**Pilot the optional Linux launcher registration helper** in place of
scripts/alpaca/desktop.py. This is a distribution component outside the
terminal process. The concrete opportunity is to recover from interruption
between creating the executable link and writing the desktop entry, and
to remove the Python interpreter requirement for that optional operation.
No claim about terminal memory follows. First compare a Python fix with
the Rust prototype. Keep Python if it meets the same needs more cheaply.

| Candidate | Benefit to verify | API and integration | Dependencies and memory | Ownership, compatibility and maintenance | Rollback |
|---|---|---|---|---|---|
| Launcher registration | Recover interrupted installs and simplify prerequisites | Stable Linux filesystem and desktop formats, two user paths | Rust std and existing desktop validator, short-lived process | Own only verifiably matching files. Low upstream coupling, review template changes and XDG rules | Keep the same layout and Python fallback |
| Scrollback export | Shorter renderer lock holds for large exports | Current writeScreenFile reads live Zig pages under the renderer mutex. The unstable VT formatter needs a compatible owned view | Snapshot and transfer could duplicate history. SDK packaging still open | High lifetime and reflow risk. Track selection, HTML, VT and permissions on every sync | Keep existing Zig action |
| Input encoding | Lower dispatch cost if profiling identifies a bottleneck | Public encoders exist. GTK composition and live modes still span runtimes | Added boundary on every key or pointer event | High IME, focus and shortcut risk. Mode snapshots need synchronization | Select existing encoder per build |

### Pilot boundary and acceptance

The [launcher pilot](tools/launcher-registration/README.md) passed the
paired registration and recovery checks. Use Rust as an opt-in helper
when avoiding a Python dependency has value. Keep Python as the packaged
default given its smaller payload and existing distribution path. Continue
with isolated M2 experiments. See [local results](BENCHMARK.md#launcher-registration).

1. Make a separate optional executable with install and uninstall for an
   explicit private prefix. Keep the terminal, configuration, system paths,
   services and Ghostty untouched. Preserve desktop-file-validate, the
   existing ID, absolute paths and duplicate and mismatch refusal.
   No daemon, VT library or runtime hook.
2. Stage and validate files privately. Never overwrite a foreign target.
   Test failure after each filesystem operation, competing installers,
   symlinks, missing icons, read-only paths, altered files and stale
   registrations. Recovery must preserve foreign changes and restore the
   prior registration or leave a clear recoverable state. Compare both
   implementations against benchmarks/registration.py and a real menu
   launch. Each installer must be able to remove its own and the other's
   unmodified output. Preserve settings throughout.
3. On the N100 alternate at least ten paired runs in disposable homes
   per implementation with identical prefixes, validators and filesystem.
   Separate first use from warm install, replacement, rollback and removal.
   Record wall time, CPU, peak sampled private pages where observable,
   compressed archive size, dependencies and failed recoveries. Report
   medians, ranges, raw samples and missed short-lived processes.
4. Promote only with zero incorrect writes or removals, complete recovery
   coverage, no confirmed regression and a measured deployment or upkeep
   benefit over improved Python. Otherwise remove the opt-in binary and
   retain the Python path. Keep the offline VT tool independent.
