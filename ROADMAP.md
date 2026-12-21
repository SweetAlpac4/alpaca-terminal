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
   termination and performance parity. Keep the private prefix removable.
   Revert the identity commit for a failed gate. No release on partial evidence.

## Candidates after Phase 1

All estimates are qualitative hypotheses. No Rust component has been added.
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

### M1 — Opt-in Rust conformance tool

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

The first Rust candidate remains the isolated VT
transcript checker over the pinned C API.
