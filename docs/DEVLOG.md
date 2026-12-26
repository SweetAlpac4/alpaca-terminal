# Engineering log

## 2026-12-21 | Repository bootstrap

- Branches main and develop began at `9256f2c973c5f8295a88ea77fb7be430eca5e5d6`.
  Both remote heads and public MIT metadata were verified before source audit
  or compilation. Git reports a non-shallow history with 18,457 commits
  reachable from Ghostty `83fb95624b0439ee660c2679b43b38c8b63769cd`.
- Preserved the original license and README. Moved upstream workflows out of
  the Actions directory so they cannot publish or moderate on behalf of this
  project. Enabled GitHub private vulnerability reporting.
- The first shell had a read-only Git directory and no network. After access
  changed, a normal Git fetch succeeded. No reconstructed commits were used.
- On the N100, the installed compiler in another application's environment
  was unsuitable. Selected Zig 0.17.0 and Blueprint 0.20.4 in a local tool
  directory. Extracted development packages locally. System Ghostty 1.4.0
  and its settings are outside the test prefixes. Baseline testing pending.

## 2026-12-21 | Baseline and memory guard

- On develop, `3a70160d5` documents the audit. The first Rust experiment
  should be an offline VT conformance tool. No component migration started.
- Local Ubuntu 26.04.1 on Intel N100, i915, GNOME Wayland plus Xwayland,
  7,151 MiB usable RAM and 4,095 MiB swap. The isolated Ghostty build had
  about 3.3 GiB available RAM and 3.6 GiB free swap at launch. Zig 0.17.0
  with -j1 and release=fast still spawned compiler helpers. At 19:49 WIB
  the kernel killed Zig (5,443,020 KiB anonymous RSS). The test session was
  interrupted. This is a compiler observation, not a terminal benchmark.
- Stopped local compilation. `b225b7eae` adds a conservative 9 GiB available
  RAM check before native builds and moves execution to hosted Ubuntu
  builders. Swap does not count as compiler headroom. This threshold is
  project policy pending measured peak requirements, not a runtime requirement.
- Harness development used the installed Ghostty with isolated XDG and Xvfb.
  It is excluded from the performance comparison. The display test checks
  solid RGB spans, cursor reports and buffer restoration. A private test bus
  avoids starting desktop portals for later runs.

## 2026-12-21 | Linux identity and validation

- The [baseline job](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/50804467797)
  on develop at `b225b7eae` built the clean upstream worktree on a
  four-CPU runner with 14,466 MiB available, two compilation jobs and a
  private prefix. The GTK launch, true colour, alternate screen and Kitty
  pixel checks passed before the desktop changes. Verified the reference
  archive checksum and ran it on the N100.
- Work on feat/linux-identity began with `8513f30f5`. Implemented the
  separate GTK identity, Linux executable, application icon, XDG paths and
  independent SemVer. Kept compatible terminfo, environment for app
  detection, private resources, the existing GTK design and all engine
  boundaries. A separate installer at `041bb6585` opts into a launcher
  only. Remove that launcher before removing a private app prefix. Revert
  the template change `961d02665` before the identity commit if needed.
- The first paired build, `17cc2f0869f47d5ee0a687cbaa2474a6a3e509c6`,
  passed CI application smoke, identity and input steps. Its run was
  superseded during VT tests. The earlier duplicate debug VT job was
  cancelled too. Neither cancelled job counts as a passed suite.
- Integrated on develop through `f84c064d013a41c8d082529bbf60d40c3ce63079`.
  The only changes in src after the first paired build were first-run
  instructions and comments. The workflow collects license files and
  manifests, verifies SHA-256 and uses the single upstream C API test
  executable which also runs the Zig VT tests (build.zig, test-lib-vt-build).
  Keep the application in development at 0.1.0-dev. No Rust was introduced.
- On docs/foundation, extended the local harness with isolated font raster
  and history checks (`35879c429`) and a tig and Pinfetch test
  (`25db7190d`). Copy/paste, mouse, keyboard, PTY reflow, shell hooks, basic
  app probes and actual image spans passed. A private test font directory
  was necessary to select JetBrainsMono Nerd Font on this host. See
  [compatibility](../COMPATIBILITY.md) for the limits of each probe.
- The first Xvfb comparison found median warm startup of 468.23 / 470.16 ms
  and idle PSS of 185.96 / 185.87 MiB (Ghostty / Alpaca). The repeated
  workload did not confirm the short throughput advantage. Samples after
  tab close showed substantial retained process memory for both builds.
  See [benchmarks](../BENCHMARK.md) for raw data and follow-ups.
- At `f84c064d0`, validated the downloaded archives, exact commit metadata
  and original MIT text, then repeated the app probes from zig-out/app on
  the target. All eight follow-up function reports matched the first set.
  The private launcher install, duplicate refusal and uninstall worked in a
  disposable home. CLI help and config checks created no Ghostty settings.
  The embedded SDK metadata still points to the build host. The completion
  files retain upstream names and must stay out of shared search paths.
- The VT step on that run exited 1. A final-lines filter captured only the
  build graph. No diagnostic survived to attribute a cause. The CI change
  on fix/vt-validation, `961804a1ebcb40aac03d2854fba8afc3151c9a4c`,
  restored upstream debug optimization, selected baseline CPU, retained
  complete diagnostics and moved the combined test before packaging.
  No filters or engine changes were applied.
- Extended the measurement harness at `d7ed7e8bd`. After ten tab cycles
  and 30 seconds, both builds retained memory with substantial run-to-run
  variation. All 44 test children recorded hangups. The second six pairs
  had warm startup 470.91 / 472.09 ms and idle PSS 184.79 / 184.57 MiB.
  The throughput comparison reversed direction to 54.86 / 51.53 MiB/s.
  No speedup, regression-free claim or leak diagnosis follows.
- The order-controlled fresh-home test at `5fdb237c3` found medians of
  1341.32 / 1340.02 ms over six pairs. OS-cold launch remains unmeasured.
  The second one-minute workloads again showed no consistent winner.
- In the follow-up set, LazyVim core 15.15.0 loaded and drew a Unicode
  buffer in Neovim 0.11.6 with update checks disabled (`56aace32d`).
  `441c7ed94dafae0b5aa5baa410d1bcbb620e7985` tested the shared VT
  libraries directly against the same byte stream and expected replies.
  This fixture is independent of the upstream unit tests.
- Integration target is develop. Keep main at the bootstrap commit. No
  release or Alpaca tag until the [release checklist](RELEASING.md) is
  satisfied. The next work is to confirm the Linux suite, measure native
  desktop latency and repeated tab retention over long sessions, complete
  the compatibility matrix and audit the exact distribution payload. The
  first proposed Rust experiment remains the offline VT transcript checker.

## 2026-12-21 | Linux CI verification

- [Linux CI](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/50811001340)
  on develop at `961804a1ebcb40aac03d2854fba8afc3151c9a4c` passed in
  23m48s. The VT and C tests reported 3,715 passes, 37 skips and zero
  failures. This verifies the debug suite. The earlier ReleaseSafe
  failure cannot be diagnosed from its truncated log.
- Verified the downloaded app and notices against SHA-256, upstream and
  project commits and the MIT text. Pixel, D-Bus coexistence and direct
  VT checks passed again. The executable matches the second benchmark
  set. Differences in the separate SDK libraries need reproducibility
  investigation. See COMPATIBILITY.md. No benchmarks were replaced.
- Evidence through `cde06f4fd46b3b2bfb1eff1d9c2b1c62f3bd81c2` plus
  this verification on docs/ci-evidence integrates into develop. Changes
  since the CI run are limited to docs and the benchmark directory.
  Keep main and the prerelease on hold. Prioritize native Wayland
  performance and memory retention next, then the remaining desktop,
  application and distribution checks. No migration during this gate.

## v0.1.0-alpha.1 preparation handoff

The draft promotion PR tracks `develop` into `main`. Before this handoff,
`develop` was `5a40a9ad96e630638bec5b386bf8db4892e8b947` and `main`
was `9256f2c973c5f8295a88ea77fb7be430eca5e5d6`. The latest app CI
tested `961804a1ebcb40aac03d2854fba8afc3151c9a4c` (run 50811001340).
The upstream v1.4.0 pin is `83fb95624b0439ee660c2679b43b38c8b63769cd`.
The executable reports `0.1.0-dev`. The tag and release are pending.
The handoff commit uses GitHub's `[skip ci]` directive to avoid starting
a build when opening this draft. Run candidate CI after validation resumes.

1. Read AGENTS.md, ROADMAP.md and this log. Confirm the current branch,
   status and remote heads. Obtain the reference artifact from run
   50804467797 and Alpaca from run 50811001340, or use the verified private
   prefixes `zig-out/baseline` and `zig-out/app` if still present locally.
   Verify downloaded archives with their SHA256SUMS. If artifacts expired,
   rebuild on a provisioned builder when authorized. The N100 ran out of
   memory with one compile job, so use it for runtime tests.
2. Run native Wayland and X11/XWayland comparisons in a disposable test
   account. Use COMPATIBILITY.md as the checklist. Start with launch and
   coexistence, then validate visual opacity, scaling, input and clipboard,
   Kitty pixels and animation, and window/tab and PTY cleanup. Exercise
   the remaining app workflows, especially Ramtop, Codex TUI and the full
   LazyVim profile. Record verified actions, backend, versions and gaps.
3. Run the BENCHMARK.md procedures with equivalent builds and settings.
   Add matched OS-cold and accelerated display trials, controlled memory
   pressure and multi-hour sessions. Repeat tab cycles, measure recovery
   and isolate retained process mappings from graphics allocations.
   Preserve paired raw data and resolve confirmed regressions before
   promotion. The Xvfb results are the starting reference.
4. Choose the release payload and audit it using docs/NOTICES.md and
   docs/RELEASING.md. Resolve package paths and name collisions, verify
   install, upgrade, rollback and removal, and investigate VT SDK
   reproducibility if the SDK is included. Complete notices and any
   required source distribution.
5. Once the evidence is complete, prepare a reviewed release candidate
   with ALPACA_VERSION set to `0.1.0-alpha.1` and update the changelog,
   compatibility report, benchmark and release notes. Run guarded Linux
   CI for the exact candidate. Verify the final downloaded archives,
   notices, commit IDs and SHA-256 sums, and repeat launch and coexistence.
   Follow the release procedure for approval, promotion, annotated tag and
   prerelease publication after all gates pass. Defer Rust experiments
   until the foundation gate closes.

## 2026-12-21 | Session 02 · Phase 1 validation

- Started on clean develop at `fb88df88217183deeb2f2a14d2efb5ef49faa892`.
  Work branch `perf/phase1-validation` integrates into develop.
  Main remains `9256f2c973c5f8295a88ea77fb7be430eca5e5d6`.
  Reviewed [draft PR #1](https://github.com/SweetAlpac4/alpaca-terminal/pull/1).
  The handoff had no PR checks. The public MIT repository is non-shallow.
  The upstream tag still peels to `83fb95624b0439ee660c2679b43b38c8b63769cd`
  with 18,457 reachable commits. Checked recent upstream advisory metadata
  and ancestry of 0af5c9e55, e257bb45e6d4 and 65ff54c67df3 in the pin.
  Refresh the upstream review when cutting a candidate.
- Rechecked the Actions log for [50811001340](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/50811001340)
  at `961804a1ebcb40aac03d2854fba8afc3151c9a4c`. It reports 3,715 passed,
  37 skipped and zero failed. Reference run 50804467797 passed. Both
  artifacts were listed as unexpired. Rechecked cached inner SHA-256
  manifests, extracted files, MIT text and notice provenance. The earlier
  f84c064d0 prefix was used only to exercise path switching. No new app
  code or candidate build. The previous ReleaseSafe failure remains
  unexplained. A documentation and benchmark handoff skips redundant CI.
- Used Ubuntu 26.04.1 on the Intel N100. Initial MemAvailable 3,743,192
  KiB, swap free 2,953,216 KiB, 96 GiB disk available, four CPUs. Checked
  resource guard in check mode only, Zig formatting, ShellCheck, Python
  syntax, diff whitespace and raw report consistency. No local compilation.
  Extracted about 919 kB of Ubuntu tools into ignored scratch storage for
  isolated Sway tests. No privileged installation, desktop capture, personal
  settings changes or forced memory pressure.
- [Intel results](../BENCHMARK.md#intel-graphics-in-a-private-compositor)
  and [raw records](../benchmarks/n100-20261221/native) cover 24 paired-workload
  launches, four additional idle intervals, Kitty pixels and 80 tab/split
  cycles across two backends. Warm Wayland median PSS was 79.91 / 79.68 MiB
  (Ghostty / Alpaca). Median PSS retained at ten seconds was 64.32 / 65.94
  MiB on Wayland and 60.96 / 62.73 MiB on XWayland. Most was anonymous.
  No leak diagnosis or performance sign-off. Keep early input timeouts,
  pointer warnings and wrapper limitations in view.
- [Workflow evidence](../COMPATIBILITY.md#additional-wayland-workflows)
  now includes private tmux reattachment, Yazi navigation, Ramtop GTK
  launch, Sonora input, Git diff, Fastfetch and unauthenticated Codex
  onboarding. The first Codex harness attempt lacked its temporary home.
  Creating that empty directory enabled both probes. Launcher upgrade
  and rollback between paths passed. Review the
  [distribution gaps](NOTICES.md#session-02-inspection-of-development-run-50811001340).
- The longer XWayland command entered its failure handler after recording
  all four exit rows. A separate one-cycle AB/BA rerun returned zero with
  12 more verified hangups. Repeat the full batch with the wrapper held
  fixed and preserve its exit code before sign-off.
- Evidence through `b221c7513`. For rollback revert this handoff, then
  `b221c7513` (workflows), `4bef54031` (Intel probes) and `3b345795e`
  (registration) in reverse dependency order. These changes affect only
  documentation and validation files. Codex assisted with tests and records.
- **Release blocked.** No main promotion, version change, tag or release.
  Next run the [physical desktop checklist](../COMPATIBILITY.md#manual-acceptance-checklist)
  in a disposable account and investigate mapping growth across longer
  runs. Collect boot, latency, wakeup, pressure and soak evidence on a
  dedicated host. Audit the application payload before guarded candidate
  CI and final artifact verification. Retain the offline Rust VT checker
  as a future candidate only.

## 2026-12-21 | Session 03 · Linux alpha candidate

Started from develop a62fa0fd1 on release/0.1.0-alpha.1. Owner feedback
applies to 0.1.0-dev. See the compatibility and benchmark records.
The new milestone policy supersedes the earlier all-or-nothing gate.
Memory retention, extensive desktop checks and the inconclusive wrapper
status remain visible beta work. No critical application failure confirmed
from those reports. Keep mandatory CI, attribution and artifact checks.
Use scripts/alpaca/package.sh for a private runtime with local theme support.
The third-party theme collection and development SDK stay out of the
release. Roll back by removing the launcher and restoring the previous
prefix. Revert the candidate commits in reverse order to undo preparation.
Record the exact tested commit, run and publication outcome after validation.

## 2026-12-21 | Session 03 · Alpha published

[PR #1](https://github.com/SweetAlpac4/alpaca-terminal/pull/1) fast-forwarded
main to develop at `b7c6862cc28a7eb697b0d3e299292a02d5da4846`.
[Exact push CI](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/50825308599)
passed in 25m53s with 3,715 passing, 37 skipped and zero failing VT/C tests.
Canceled redundant PR and post-merge builds 50825316324 and 50830885563
during provisioning. Only the exact develop run counts as a pass.
[The GitHub prerelease](https://github.com/SweetAlpac4/alpaca-terminal/releases/tag/v0.1.0-alpha.1)
uses annotated tag object `20807b62744fdea9d758580821d28ebbf24d8582`.
Third-party themes and the SDK are excluded. After downloading the CI zip
and checking its Actions digest and inner manifest, completed the notice
inventory as recorded in docs/NOTICES.md, staged the private runtime,
re-extracted it and verified the version and payload. The final two
additional protocol license texts left all runtime files unchanged.
Re-downloaded all three draft assets, compared the manifest, SHA-256
and extracted tree to local staging, then published as a prerelease.

| SHA-256 | File |
|---|---|
| c24591a314c90df4d4e5719cd34de1eeefa785163ac868b6faf7c36c54b8d7d9 | Actions artifact 17449622770 |
| 10bfa45a8939a681b66c7eb7ef46df7af7e58ee701afb2761d678ddc68e51561 | CI app.tar.gz including SDK |
| 16acc82280f9f38cf352e0a46318167dce9b4cdfa70bec5c45554ce3867ef08e | CI NOTICES.tar.gz |
| f8d4858d9266a6f2efb8a933672d21f06dc937eaae5fb5227f7beb1899ae3600 | Released app.tar.gz |
| bb9051c2072ecc3920811f7e965ea81d4fbb35a671d15f11b0153f590e7edd11 | Released NOTICES.tar.gz |
| 77ac9915d485935549e6783b9515bd9f0dc57273dd8c357278d66a80ac6dae8b | Extracted alpaca-terminal |

The [runtime checks](../COMPATIBILITY.md#alpha-runtime-checks) support the
alpha gate. Beta investigations remain open. Do not move the tag. Restore
a prior prefix for rollback or withdraw faulty assets and cut a corrected
version. Next work may start on the offline Rust harness only.

## 2026-12-21 | Session 03 · Phase 2 developer harness

- Synced the release evidence to develop at 323ea5648 and created
  feat/rust-vt-harness. Commit 93370150d adds the standalone tool.
  [Linux check 50832164092](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/50832164092)
  at `ba2763512b0869942731c18782e28fb00c4f17f0` passed Rust formatting,
  Clippy with warnings denied, five tests, build and C comparison using
  rustc 1.100.1. The Rust-only dispatch reused the SHA-verified app
  artifact from 50825308599. The full app job was intentionally skipped.
  The new post-build Rust step awaits a future full Linux build.
- Local rustc 1.99.1 and Cargo used one job and no registry downloads.
  Both trusted prefixes passed five tests, C allocation denial, Python
  comparison and negative fixtures. LeakSanitizer reported no leaks on
  these test paths. Shared library SHA-256 values were
  `7aa5a978ceea673f67d52b8c9fa7d606b98c04835a4d3d6df560a7b0e9052cc3`
  (reference) and
  `56f2d661bfff8f07c4053c5d6eb51351a306808cc54653fa6ae15fc472621454`
  (alpha CI SDK). The 211 export names and 52,170-byte ABI schema matched.
  This evidence does not establish SDK reproducibility or ABI stability.
- Integrate the validated branch on develop. Keep main and the annotated
  release at b7c6862cc. Revert this documentation, then ba2763512 and
  93370150d for rollback. No production dependencies or behavioral changes.
  Codex assisted with implementation, validation and records.
- Next compare transactional launcher registration with an improved
  Python baseline under the [production pilot](../ROADMAP.md#first-production-candidate).
  No production rewrite authorized by this experiment. Preserve the beta
  test backlog and investigate retained memory independently.

## 2026-12-22 | Launcher registration pilot

- Started from clean develop at `4bb3a6029`. PR #1 was already merged
  and the latest checker-only run, 50832164092, passed at ba2763512.
  The owner uses the published alpha daily, reports that it feels the
  same as Ghostty, and has found no issues that disrupt daily use.
  The individual compatibility rows remain open where indicated.
- On `feat/launcher-registration`, tested
  `db8c220843b5c32968606320f85bf7ef4bfa23bc`.
  The alpha script published the link before validation, left a truncated
  entry on some failures, and could leave one file that neither alpha
  install nor uninstall could recover. The corrected Python and independent
  Rust helper stage a complete entry, validate before publishing, and
  order the link so the recoverable visible state is a desktop-only entry.
  They keep the alpha file layout, refuse conflicting content and cross-remove
  unmodified output. Revert db8c22084 and this evidence commit to roll back
  the source change. Existing registrations can be removed by either helper.
- [Launcher CI](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/51038283636)
  passed formatting, Clippy with warnings denied, release build and 80
  injected SIGKILL/EIO cases. Local runs also checked both directions of
  interoperation with the verified alpha script, missing assets and validator,
  altered files, symlinks, read-only paths, competing installers, prefix
  switching, unchanged settings and Rust with a validator-only PATH.
  The legacy helper does not participate in the new locks.
- The [paired N100 trials](../BENCHMARK.md#launcher-registration) used 12
  alternating pairs, the same local ext4 filesystem and verified published
  and CI alpha prefixes. Warm install median wall time was 76.37 ms for
  Python and 10.66 ms for Rust. Sampled warm USS was 8,748 and 508 KiB.
  Gzip payloads were 2,285 and 205,450 bytes. Rust saves the Python
  runtime prerequisite for this operation. Keep it source-built and opt-in
  because the Python payload is smaller and already packaged.
- The repository resource check reported 2,220 MiB available at the start.
  No Zig compilation took place locally. GTK launched the registered ID
  through both helpers on private Wayland and Xvfb. The real alpha runtime
  had the expected bus owner and resource root and its synthetic child exited.
  The isolated Xvfb smoke and coexistence runs on verified binaries passed.
  Broader fresh headless Wayland tab and graphics trials hit the existing
  2 GiB memory guard on the reference, so their diagnostic rows are kept
  as incomplete. All three tab-probe children were absent afterwards.
  Previously verified Wayland and XWayland pixel evidence remains scoped
  to the runs in COMPATIBILITY.md. No physical menu or power-loss sign-off.
- Proceed with an offline M2 scrollback export experiment on its own
  branch and the verified SDK. Codex assisted with the code and evidence.

### Launcher integration CI follow-up

- The launcher check passed on [develop at e2402736a](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/51038784706).
  Both attempts of the [full Linux workflow](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/51038784483)
  stopped at the resource guard before Zig compilation. The private
  runner reported two CPUs and 6,924/6,819 MiB available. The guard
  requires 9,216 MiB. The repository reported zero registered self-hosted
  runners. The verified alpha app and pinned upstream artifacts were
  reused. No fresh combined VT suite or app archive was produced on develop.
- In the first XWayland recheck the runner shell lacked xdotool on PATH.
  The incomplete capture reached the reference graphics assertions and
  then stopped before tab input. The reference child was gone afterwards.
  Used the previously extracted xdotool 3.20160805.1 and its libxdo from
  the private tool tree on the repeat.
- As local memory became available, rechecked Ghostty
  `ee7d1c5e0b412641583f8c3572111548aac5a484b9ef6784792d19a3eadac930`
  and the alpha executable `77ac9915d485935549e6783b9515bd9f0dc57273dd8c357278d66a80ac6dae8b`
  in private Intel Wayland and XWayland. Both fixed-wrapper AB/BA runs
  with `benchmarks/native.py --cycles 1` returned zero. Each backend
  confirmed twelve hangups, and all 24 test PIDs were gone at recheck.
  Both executables rendered matching Kitty spans through replacement and
  animation and zero colored spans after deletion. Minimum available
  memory in the passing captures was 2,644,300 KiB. Revert this
  documentation commit to drop the follow-up records.

## 2026-12-22 | Mayrell branding

- Started `feat/alpaca-branding` from develop d6ac5d359. At 46a139a5d,
  used the owner-supplied image as the source, masked the exterior by its
  mint rim, and generated eleven PNG sizes. The three smallest sizes use
  source rim coverage to keep the frame visible. Reviewed the
  [contact sheet](../images/alpaca/contact-sheet.png) on light and dark.
- Checked regenerated pixels with Pillow 12.1.1 and Zig formatting.
  The standalone GTK resource generator and GLib packed 18 icon
  entries. The desktop template passed desktop-file-validate, and
  installer/uninstaller checks resolved the 256 px icon in a disposable
  home. A synthetic prefix through package.sh round-tripped all 18
  hicolor files byte for byte. AppStream reported the pre-existing
  developer ID warning and missing content-rating info on the unchanged
  metadata.
- This validates assets, resource generation and packaging with a
  synthetic prefix. Native window appearance and a rebuilt release
  archive await normal application validation. Skipped automatic full
  Linux CI for this asset update and used no full Zig build. A draft
  promotion to main awaits a validated release candidate.
- For rollback revert this documentation commit, then 46a139a5d.
  Codex assisted with the asset tooling and validation.

## 2026-12-22 | M2 offline scrollback

- Branched `feat/scrollback-export` from validated launcher work at
  e2402736a. The prototype at 72ad85571 borrows the pinned SDK's history
  selection through a C adapter. At `016bff0884843f3934d036b953c020c1f88f1712`
  it compares allocated and streamed formatting with the same history
  limit and verifies the same fixture after a full compression pass.
  The existing GTK export, renderer and PTY path can be used as before.
- The first SDK-only CI run 51039948328 failed Clippy on a test-only
  import. Moved the import to the test module. The
  [repeat SDK run 51040377501](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/51040377501)
  passed formatting, Clippy, nine tests, build and ctypes parity with
  Rust 1.100.1 and the retained SHA-verified alpha SDK. The local Rust
  1.99.1 run passed the same nine tests plus the C fixtures and replay
  comparisons on both verified SDKs. LeakSanitizer reported no leaks in
  those Rust test runs. There was no local Zig build.
- Synthetic fixtures check Unicode and wide cells, color and bold, HTML
  escaping, soft wraps and reflow, alternate-screen exclusion, restoration
  and compressed history. A bounded sink refuses overflow and propagates
  a broken writer or a contained callback panic. The C fixture receives
  optional command text and exit status on synthetic OSC 133 and checks
  the latest OSC 7 directory. The shipped Zsh hook sends no command text
  at output start. These observations do not reconstruct past commands.
- On the N100, 12 resident and 12 compressed alternating pairs each
  formatted 6,124,228 bytes. Median sampled PSS fell from 54.67 to
  48.78 MiB for resident history and 56.43 to 50.85 MiB for compressed
  history. After compression the streaming path still increased median
  PSS by 47.18 MiB while the engine restored pages. Median export times
  were 42.60 → 36.54 ms and 63.62 → 59.39 ms. Raw counter samples and
  the earlier pilot are in [BENCHMARK.md](../BENCHMARK.md#m2-offline-scrollback).
- The SDK test has no renderer mutex or live PTY. GTK already uses a
  bounded writer. The production acceptance gate needs an equivalent
  comparison under active rendering, including lock duration, memory
  and cancellation during reflow. Leave M2 on its feature branch.
  Try a bounded owned history window next and measure it against the
  existing Zig action. No real scrollback was read or retained.
- Roll back the prototype by reverting this evidence commit,
  016bff088 and 72ad85571, in that order. Codex assisted with the
  prototype, validation and records.

## 2026-12-22 | M2 bounded history boundary

- Resumed `feat/scrollback-export` at 324d780f0. The SDK-only
  [run 51043827815](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/51043827815)
  at 6241b273d passed eleven tests. The new range fixture identifies a
  fidelity failure when independently formatting and concatenating
  physical-row windows in plain, VT or HTML. Fresh lookups follow the
  current geometry after reflow and return empty after trimming.
- [Ownership audit](../ARCHITECTURE.md#bounded-history-windows) identifies
  the existing Zig preserved-page primitive, a borrow lifetime and
  formatter state that cannot cross the current public C boundary.
  The released GTK action can be timed externally. Comparing an
  application candidate and instrumenting the mutex requires a fresh
  build. The [capacity probe](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/51043754255)
  confirmed the private job lacks headroom, and no authorized
  alternate builder is available. Keep the experiment on its feature
  branch. Do not promote the SDK row-window path.

### Production scrollback reference and physical-page probe

- At 950ca3a3e the fixture also joined actual physical pages, using only
  opaque node equality within the pinned SDK borrow to determine a page
  boundary. Byte parity failed both with and without inserted separators.
  The continuous formatter is needed to distinguish hard breaks, soft
  wraps and trailing state. [SDK run 51045163867](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/51045163867)
  passed twelve tests, formatting, Clippy, build and ctypes replay.
  The reference SDK also passed the local test suite.
- The alpha artifact at b7c6862cc exercised its production Zig scrollback
  action with a private temporary directory and synthetic PTY. Raw Xvfb
  [runs](../benchmarks/n100-20261222/m2-export) cover short and long
  histories, compression enabled and disabled, and an active PTY.
  The initial setup found a nonvisible X11 window and then used an
  unsuitable F10 injection. Limiting focus to the visible test process
  and using Ctrl+G resolved those harness failures.
- The 5,055,630-byte idle long export had the same digest in the
  compression-enabled and resident controls. The long compressed runs
  observed 274.02/260.91 MiB median peak PSS/USS. At one and sixty
  seconds those medians were 231.95/218.85 and 229.54/216.71 MiB.
  With the controlled PTY load, median injected-key time was
  33.92 → 108.59 ms and parser-fenced throughput was
  30.48 → 18.31 MiB/s (no export → export). Low-level wakeup
  tracing was denied by the host. The samples contain dispatcher counts
  and no mutex duration.
- These are reference measurements for the existing action. An equivalent
  new GUI path has not been built, so there is no comparative live lock,
  concurrent reflow or cancellation result. The SDK rejects the candidate
  fidelity hypothesis and the native resource guard remains in force.
  Keep the Zig action in use. Revert this evidence, 950ca3a3e, the
  bounded-export audit and 6241b273d to remove this follow-up. Codex
  assisted with the tests, scripts and documentation.

### Preserved pages and writer staging

- On `feat/scrollback-export`, `84b24b6f0` shares the production
  formatter traversal with an offline preserved-page probe. Its tests
  compare hard and soft physical joins, wide spacer endpoints, plain,
  VT and HTML and decode allocation refusal. The filtered Zig VT/C
  test binary reported 37 passes, including the three formatter tests
  selected for this change. The full native VT/C suite was run only
  for the verified develop build. No GTK compilation ran on the N100.
- The [paired trials](../BENCHMARK.md#preserved-zig-pages) exercised
  resident and compressed scrollback with and without competing parser
  activity. All 72 long VT exports matched across modes. Compressed
  idle median sampled PSS increase was 47.09 MiB for the production
  formatter and 0.39 MiB with preserved streaming. The preserved version
  kept the compressed pages cold. Its lock timing overlapped with the
  baseline range.
- Staging the whole output moves file writes outside the mutex and
  keeps a single owned capture. In the resident runs it added 4.63 MiB
  of sampled PSS and lowered median throughput from 126.75 to
  120.09 MiB/s. It remains an offline comparison. Releasing the mutex between
  bounded windows lacks sufficient content-revision guarantees.
- The [current GTK action rerun](../BENCHMARK.md#production-action-on-the-verified-develop-build)
  confirms the cost of the shipping path at `1c5641488`. Its idle
  export matches the prior alpha digest. `1eabbb419` aligns the
  offline color options with GTK after identifying 124 foreground and
  background OSC pairs as the only difference. The final offline VT
  fixture matches the production digest. Actual GTK candidate input
  latency, renderer lock timing and cancellation remain open.
- Revert this evidence commit, `1eabbb419` and `84b24b6f0` to remove
  the experiment and records.

## 2026-12-22 | M2 native GTK scrollback export

- On `feat/scrollback-export`, merge `633f2a311` synchronized the
  verified develop baseline `1c5641488` while preserving the prototype
  history. `a1cbbd824` wired the preserved Zig formatter into the real
  GTK action for history, screen and selection. A Linux probe records
  mutex duration and supports live-page and allocation-failure
  comparisons. The ordinary actions use the preserved traversal.
- The [first native batch](../BENCHMARK.md#rejected-per-page-mapping)
  exposed a cold-history latency regression despite a large memory
  reduction. Long compressed median input latency increased from
  106.36 to 197.96 ms. The same-binary probe showed a median mutex hold
  increase from 91.50 to 190.60 ms. `038b0421b` replaces per-page
  mappings with a lazily grown aligned buffer. The formatter keeps
  ownership and one continuous capture under the same mutex.
- Reused the existing Codespace, its Ubuntu 26.04 builder and all Zig
  caches. The derivative image's package inventory adds
  `libxml2-utils` and otherwise matches the verified develop inventory.
  The initial and revised app builds took 269.23 and 181.55 seconds
  with zero cgroup OOM kills. The revised filtered VT binary passed
  40 loaded tests, including the two-cold-page fixture with one
  permitted scratch allocation. Remote Xvfb checks and the 12 matching
  SDK tests passed. Both archived test builds transferred with sealed
  manifests and verified upstream and MIT provenance.
- Corrected a Wayland helper import in the isolated Python PTY fixture
  and resumed the interrupted resident series after seven completed
  pairs. The Wayland fixture's paced key injection passed two native
  export pairs with the revised candidate. The first candidate's
  incomplete Wayland rehearsal is retained with the initial reports.
- The revised build passed byte parity for Xvfb history, screen and
  selection fixtures, plus repeated exports, concurrent PTY overwrite,
  pruning and resize. Allocation refusal and the writer size limit
  kept partial files private and removed them on failure. The local
  Intel Wayland and XWayland wrappers matched Kitty frames and
  confirmed all 24 fixture PTY processes exited.
- [Ten revised compressed idle pairs](../BENCHMARK.md#reusable-aligned-mapping)
  reduced median incremental PSS from 47.11 to 0.41 MiB and export time
  from 107.17 to 84.24 ms. The same-binary probe showed a 68.50 ms
  median mutex hold versus 88.21 ms on the live path. Active p95
  input was 116.92 versus 117.48 ms across twenty pairs.
- The revised archive's observed resident input tail was higher than
  develop's across both ten-pair batches. The twenty-pair same-binary
  comparison reversed that direction when isolating formatter mode.
  Keep this discrepancy open for a dedicated host. The tested native
  integration and reproducible evidence stay on the feature branch.
  Next review the resident tail and test slow writer paths and a
  physical desktop session before broader promotion. Codex assisted
  with implementation, validation and records.
- The Codespace API reported `Shutdown`; the primary CLI account
  was restored. Test binaries remain in private prefixes. For rollback
  revert the integration and follow-up code in reverse order,
  `038b0421b` then `a1cbbd824`.

## 2026-12-22 | M2 promotion review and M3 feasibility

- Reviewed `feat/scrollback-export` at `912d7b97a` against develop,
  including native ownership, test-only SDK code and the two sealed
  archives. Verified the same checksummed executable paths used in the
  earlier native trials. Source `485be5306` removes the experimental
  environment modes from the GTK action. Syntax and formatting checks
  passed. `038b0421b` remains the exact instrumented build for the
  comparisons. The production cleanup awaits an exact-source rebuild.
- The [resident follow-up](../BENCHMARK.md#resident-latency-follow-up-with-cpu-affinity)
  completed two fixed 24-pair series with application and controller
  affinity and thermal samples. Archive input p95 was 96.83 → 99.36 ms
  with a paired-bootstrap difference interval of −8.92 to +6.90 ms.
  The isolated live/preserved comparison yielded 116.17 → 101.07 ms.
  Sustained host I/O PSI leaves dedicated-host and physical-session
  tail validation open.
- An isolated FUSE sink held each write response for 2 ms. The
  [slow trials](../BENCHMARK.md#slow-and-backpressured-export-writes)
  matched the production bytes for fixed history under concurrent PTY
  activity. Median mutex holds were 2777.04 and 2782.59 ms in the
  live/preserved comparison. Both injected filesystem errors removed
  the partial output. Quit requested during the write waited for the
  completed export on both artifacts. A bounded producer queue does
  not solve this inherited stall once the queue fills.
- The [promotion report](M2-PROMOTION.md) records the remaining exact
  artifact and timing gates, the error and cancellation behavior, and
  rollback order. The [M3 audit](M3-FEASIBILITY.md) proposes an offline
  pinned-SDK viewport replay as a frontend dependency exercise.
  The experiment has no GTK or shipping Rust changes.
- The Codespace stayed shut down and `SweetAlpac4` is active. No
  native rebuild was needed for these comparisons. Only the C FUSE
  fixture was compiled locally with extracted Ubuntu headers. The
  mounts and their helper processes were cleaned up. Codex assisted
  with the fixture, source review and evidence.

## 2026-12-24 | M2 resident VT export

- Started `perf/m2-vt-runs` from clean `feat/scrollback-export`
  `1127515da`. Reused the sealed `7d91a961c` M2 and `1c5641488`
  original develop controls and the verified Ghostty pin. Current develop
  `c377e4b69` contains the separate cursor scheduling change.
- At `c0f15be0f54fc8666bed6bfd8edc7d18f988e6f8`, batch groups of
  eight eligible VT cells in the existing buffer. A differential test
  uses coordinate tracking as the per-cell reference. No new allocation,
  renderer, PTY, ABI or installation change. At `79c9f28f0`, record GTK
  main-thread CPU and summarize the path-to-key gap. Verified the new
  fields on a private Xvfb pair and replayed the old reports.
- The N100 lacked native build capacity. The existing Ubuntu 26.04
  Codespace admitted GTK with 14,710 MiB available and 7,859 MiB disk
  free. The build took 189.55 s with zero cgroup OOM kills. Recovered
  the completed trial after SSH log interruption, checked the manifest,
  commit, tree and upstream IDs and verified the private executable
  SHA-256 `cd59968ddc561b9b24aeee9c4f9415e7446abad43711c0e333bee03359538462`.
  The Codespace returned to Shutdown.
- Passed Zig formatting, AST and diff checks, the 41-test focused VT
  run and the expanded 160-test run (overlapping, 126 formatter cases),
  12 matching SDK tests, Xvfb smoke, identity, input, repeated screen
  and selection export, concurrent overwrite and two writer failures.
  Reused prior full VT/C and FUSE evidence for context only. The full
  suite, real slow filesystems and physical displays remain unverified
  for this candidate.
- [Paired measurements](../BENCHMARK.md#m2-resident-vt-export-follow-up)
  cover two controls and two hosts, 24 pairs per combination. The
  192 resident exports matched. Against clean M2, median main-thread
  CPU was 52.92 → 48.60 ms on EPYC and 66.88 → 63.65 ms on N100.
  Corresponding key p95 was 61.47 → 66.19 ms and 100.13 → 101.08 ms.
  Both p95 difference intervals cross zero. Against the original
  develop control, N100 p95 was 92.73 → 90.34 ms, also inconclusive.
  A temporary wrapper failed after this last benchmark returned.
  All expected rows and hashes were independently checked. See the
  benchmark record for variability, controls and pressure.
- Two compressed Wayland pairs reproduced the earlier PSS observation
  (47.09 → 0.37 MiB median growth) and matched the same output within
  each pair. The memory guard paused collection between pairs.
- Both [Intel graphics checks](../COMPATIBILITY.md#m2-vt-batching-candidate)
  passed after retrying XWayland once capacity recovered. Verified 24
  PTY hangups and exits, matched Kitty pixels and 18 icons. A prior
  reference opacity miss and memory stop remain recorded.
- Keep M2 separate. Trace renderer lock acquisition, main-thread waits,
  filesystem and PTY timing on a quiet N100. Test a larger fixed series
  before combining with current develop. Allocator attribution and M3
  viewport replay remain separate follow-ups. For rollback revert
  `c0f15be0f` for the formatter and `79c9f28f0` for the optional
  metrics. Revert this evidence commit to remove the new reports.
  Codex Business assisted with implementation, review and validation.
