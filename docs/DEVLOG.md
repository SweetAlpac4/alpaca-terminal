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

## 2026-12-23 | Day 3 · Runtime consolidation

- Started from develop `1c5641488` and cherry-picked the cursor-only
  change as `9515f5c204bc08b719e96b064037dc8379ab8239` on
  `perf/cursor-scheduling`. Reviewed focus delivery, renderer thread
  ownership and the libxev timer reset and expiry path. OpenGL texture
  reuse remains on `perf/runtime-resource-lifecycle` at `d401bf7db`.
- Reused the approved existing Codespace and cached Ubuntu 26.04
  builder image. The guard admitted the app at 14,727 MiB available
  and 8,400 MiB free disk. Build time was 293.51 seconds. The guarded
  app passed 39 focused engine tests, Xvfb smoke, desktop identity and
  mouse, keyboard and clipboard checks, plus five matching SDK tests.
  The sealed archive SHA-256 is
  `5905a986d241da64ffe44d005203c88fa3a08e61f7f5a13cd0b1be63a065d9ca`.
  The archive includes the private application prefix. The verified
  executable SHA-256 is
  `b8aa2c9fac2159e1bc1700b65b1459a2fd155c12a45a05a25f31a5a269db583d`.
  Verified the archive and notices and confirmed Codespace Shutdown.
- M2 remains on `feat/scrollback-export`. Report commit `1127515da`
  records clean source `7d91a961c`, exact parity and writer-failure
  checks, 47.09 → 0.37 MiB Wayland compressed export PSS, the inherited
  slow-writer quit stall and the resident key-latency blocker.
  The two production source commits remain independent.
- The isolated cursor build removed 10 renderer dispatches per three
  seconds for both steady and hidden cursors on native Wayland and
  XWayland. Blinking pixels, alternate screens, workspace restoration,
  tab and split focus, Kitty redraws, glyphs and native shell workflows
  passed. The four-pair sustained Wayland replay measured median
  throughput of 59.51 → 60.15 MiB/s with paired differences ranging
  from −1.24 to +2.84 MiB/s. The measurements establish no whole-process
  CPU or PSS improvement relative to pinned Ghostty. See
  [benchmarks](../BENCHMARK.md#day-3-session-2) and
  [compatibility](../COMPATIBILITY.md#day-3-session-2).
- The bounded Wayland trace balanced the observed GTK, GDK, GSK,
  EGL and DMA-BUF lifetimes after window closure. The longer runs
  attributed about three quarters of retained PSS to mappings with
  the secondary malloc-heap layout. The remaining heap and GPU
  allocations need attribution before any production lifecycle fix.
  Retained the texture experiment on its original branch given mixed
  GPU timing results.
- The guarded Codespace build substitutes for a repeat attempt on the
  private Linux Actions runner, previously measured below the 9 GiB
  guard. For rollback, revert the `perf/cursor-scheduling` merge on
  develop with `git revert -m 1 <merge-commit>`. On the feature branch,
  revert its documentation and validation commit and then
  `9515f5c204bc08b719e96b064037dc8379ab8239`. The isolated archive is
  available for owner testing without an installation change.

## 2026-12-24 | Private compositor opacity check

- On `fix/native-opacity-readiness` from develop `c377e4b69`, a prior
  XWayland check saw the white desktop at the first opacity sample.
  Keep the initial 500 ms delay and retry only a pure white center
  within the existing ten-second wait. The first nonwhite sample must
  still be neutral gray in the 120–135 range. Process exit stops polling.
- `python3 -B benchmarks/test_native.py` passed four regression tests.
  Ran the graphics phase against the pinned Ghostty `83fb95624` and
  verified Alpaca `9515f5c20` prefixes on private Intel compositors.
  Both rendered center RGB `7f7f7f`. Kitty replacement, animation and
  deletion passed with 1,815 solid color spans on XWayland and 1,890
  on Wayland. The delayed frame was simulated in the regression test.
  No app rebuild or change to the daily installation. Revert this
  commit to restore single-frame sampling. Codex Business assisted.

## 2026-12-26 | Launcher ownership checks

On `feat/packaged-launcher` from `c377e4b69`, both helpers now compare
the literal link target. Component normalization previously let a helper
remove a manually edited link containing an extra `./`. Both refuse root,
missing or empty HOME, and linked executable or icon files during install.
Keep the trusted prefix and XDG roots under the user's control.

Rust 1.99.1, locked offline release, formatting and Clippy passed. The
tested helper SHA-256 was
`dc980b1cd28ef547b3c5cabe0ebcb5f9796ffa22ce73d4bee3d456bb5caa9727`.
All 80 injected failures recovered. Both helpers cross-removed the
published alpha's registrations, refused edited links and passed upgrade
and rollback between the verified alpha and cursor prefixes. Revert this
commit to undo the checks. Next verify packaging and measure both paths.

### Packaging the launcher

On `feat/packaged-launcher`, tested the helper at `6617c6a34` against the
verified `9515f5c20` runtime. Both helpers registered and removed the
launcher on private Intel Wayland, XWayland and Xvfb. The six GTK launches
resolved the expected application owner and resource directory. Each PTY
child exited. No change to either installed terminal.

Stage from authenticated archives, with a locked offline native build,
Python recovery, matching Rust notices, package provenance, normalized
archive metadata and fresh extraction checks. Linux CI must exercise the
packaged helpers after the guarded app job. ShellCheck and syntax checks
passed. Next run the labelled rehearsal and compare the artifacts and
registration samples. Revert this packaging change to restore the prior
Python-only staging process. No new release or CI pass is implied.

## 2026-12-26 | Contribution and support paths

On `docs/public-readiness` from `927182d30`, replaced inherited Ghostty
triage and vouch prompts with a local issue form and PR guide. The
upstream records remain available in the pinned history. Verified that
GitHub Issues and private vulnerability reporting are enabled. Added build
and test entry points, dependency review guidance, reporting expectations
and a conduct policy. Checked YAML, links and diff whitespace. These
templates take effect on the default branch after promotion. Revert this
commit to restore the prior repository guidance. Next update installation
and compatibility evidence. Codex assisted with writing and checks.

### Launcher and packaging acceptance

On `docs/public-readiness`, checked `24484467c` staging and the
`927182d30` integration including #4. Two builds using authenticated
`9515f5c20` inputs yielded identical rehearsal archives. Hashes, isolated
runtime checks and the interrupted Wayland focus run are retained in
[the report](../benchmarks/n100-20261226-launcher). An unchanged repeat
passed. All 80 injected errors and interruptions recovered. A bad input
digest, wrong release revision and incorrectly labelled mode were refused.

On local ext4 the 12-pair warm medians were 99.62 / 31.55 ms for Python
and Rust. The same-archive local installation trial measured 325.64 /
257.63 ms, excluding downloads. Historical timing differences persisted
with older binaries. See [the controls](../BENCHMARK.md#packaged-launcher-rehearsal).
Use the native helper by default for registration in new packages and
retain Python recovery. The published alpha is unchanged. Revert this
evidence and documentation commit to restore the earlier guidance.
Next require exact candidate testing and artwork review. Codex assisted.

## 2026-12-26 | Independent mascot

On `feat/original-mascot` from `927182d30`, retired the previous reference,
master and derivatives because redistribution rights were unconfirmed.
The published alpha.1 and four retained app CI archives instead contained
the older silhouette. Their ten installed and twelve embedded icons each
matched the alpha source. The earlier launcher rehearsal used the retired
icons. Do not distribute that build. No historical objects were rewritten.

The new text-only master and two small pixel grids preserve the mint
terminal frame. Reviewed the light and dark contact sheet, regenerated
all eleven sizes, and checked the 18 hicolor and GTK paths. Require matching
installed and embedded icons before upload and during packaging. The old
binary fails the new check. Validate the rebuilt app on both backends.
If this change fails, restore the independent alpha.1 silhouette and
rebuild. Do not restore the retired design. Codex assisted.

## 2026-12-26 | ALpy and compatible commands

On `feat/alpy-command` from `a6251e892`, use the owner-selected name
ALpy for the menu, window, About dialog, notifications and version output.
Keep the desktop ID, configuration, upstream compatibility signals and
`alpaca-terminal` executable. The Linux build script and package expose
`bin/alpy` as a relative link. Both helpers manage both command names for
the new template and leave unrelated short names alone for old prefixes.
A matching desktop entry identifies an interrupted operation. Retry with
the same prefix and environment. Never use the old alpha helper for the
new two-link layout.

The helper SHA-256 was
`46b3875382b87ab67b1fd097e3a9b32038cdacf29dda7bb2479926e2f3f0a3ab`.
Formatting, Clippy, ShellCheck and Python syntax checks passed. Both
helpers recovered 80 alpha and 96 ALpy injected failures, including
interruption between links. Tested duplicate and foreign commands, repair
of either missing link and published alpha interoperability. Next run
guarded full CI. Unregister both names with a current helper before
reverting this commit. Codex assisted.

### Public guide and naming

On `docs/public-readiness`, documented `5bfa3aebb` and the shorter ALpy
command while keeping the published alpha.1 installation path explicit.
Captured the published `b7c6862cc` binary (SHA-256 `77ac9915d485935549e6783b9515bd9f0dc57273dd8c357278d66a80ac6dae8b`)
in a dedicated Xvfb display with temporary HOME, a synthetic Zsh prompt
and a small palette script. The image shows the released name. No personal
display or settings were captured. Checked local links, verified the
download commands through +version and exercised the alpha.1 installation
example in a fresh home. The two-link package requires a separate check.
Revert this guide commit to undo the documentation change. Codex assisted.

### Validate every command in registration measurements

On `docs/public-readiness` after `e7f6f6e9e`, the menu, replacement and
timing fixtures now check both command links and the desktop entry
after the timed interval. The tests derive the expected layout from
the packaged alias independently of the launcher's menu-name check.
They reject incomplete cleanup and require matching version output for
both registered commands during application checks. Reverting this test
change restores the original single-command assertions.

Both helpers passed upgrade and rollback on older packages, the alpha.1
Xvfb menu test, a mixed-layout timing fixture and an archive control.
Synthetic missing, edited and dangling short commands all failed the
assertions as intended. These checks precede running the new combined
application build. Codex assisted.

### Embedded glyph notices

On `docs/public-readiness` from `23c3dea0c`, inspected standalone SFNT
tables in the verified alpha.1 executable. Found six faces, including
10,410 mapped codepoints in Symbols Nerd Font 3.4.0. Compared glyph
names with the pinned font patcher. Added all seven LICENSE files in the
3.4.0 glyph tree after checking Git blob IDs and normalized text equality.
The existing notices collector copies this directory. Recheck the staged
archives and remaining component rights before release. Revert this
change only with equivalent replacement notices. Codex assisted.

### ALpy development build and installation trials

On `docs/public-readiness`, reviewed [the Linux build](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/51940842669)
of `1d6d7fd39` (same tree as `5bfa3aebb`). The native build, VT and C
suite, GTK and offline Rust checks and packaging passed. Verified the
artifact digest before staging twice. The resulting [build record](../benchmarks/n100-20261226-launcher/alpy/BUILD.txt)
binds the binaries and inputs. Verified 18 installed and 18 embedded
icons in the binary. The 8 older feature tips received only the same
image sources, provenance and generator through ordinary commits.
Old Git objects remain reachable. Never redistribute the earlier design.

On the N100 both helpers passed the alpha.1 switch and rollback, menu,
failure and recovery checks. The two-link warm registration medians were
110.75 ms Python and 39.60 ms Rust. The separate local totals were
342.79 and 272.29 ms. See [paired results and ranges](../BENCHMARK.md#alpy-registration-and-local-installation).
The native helper is the default for new packages. Keep Python for
recovery. The private Xvfb screenshot shows the tested development build
and a synthetic profile. See [compatibility](../COMPATIBILITY.md#extracted-alpy-preview).
Revert this evidence commit to restore the prior guide. Rebuild the
versioned tree with the new glyph notices before release. Codex assisted.

### Integrated ALpy validation

On `docs/alpy-validation` recorded the exact `develop` build at
`38ec65998fbd5d30030211f4c7746c820e8c8af5`. Both required workflows
passed. The [staged results](../COMPATIBILITY.md#integrated-build-on-2026-12-26)
cover both backends, launcher recovery, the expanded notice tree and
actual pixels on an N100. No daily executable or real profile changed.
The earlier build and this one have byte-identical terminal binaries,
Python helpers and native helpers. Staging repeated locally. Hosted
packaging hashes differed from local hashes.

Warm registration took a median 80.87 ms for Python and 12.68 ms for
Rust in [12 alternating pairs](../BENCHMARK.md#integrated-development-build-at-38ec65998).
A separate local installation trial retained one 234.49 ms native
registration delay. A second set of 24 pairs did not reproduce it.
Keep timing variability visible. Do not extrapolate to interactive
performance. Hold release for attribution, historical review and a
versioned rebuild. Revert this evidence commit to undo the records
without changing the app. Codex assisted.

### 2026-12-26 | Symbol font distribution review

Integrated the evidence in #9 at `ea33c47eb` after checking 72 table
cells and the archive, runtime and fault records. On
`release/0.1.0-alpha.2`, supplemented seven Nerd Fonts notices with
seven source-project notices. Recorded Weather Icons attribution and
mapped the Hack source for extra glyphs. Check the six standalone
SFNT spans and the checkout license directory during packaging.
The retained `38ec65998` binary matched the inventory. A changed font
byte and a missing notice failed separate negative controls.

Keep logo permissions and custom SVG provenance under review.
Reverting the inventory check requires equivalent release verification
and retention of the notices. Codex assisted.

### 2026-12-26 | Version and provenance gates

On `release/0.1.0-alpha.2` at packaging parent `a5cdfd583`, the local
rehearsal from the verified `38ec65998` inputs passed the new font and
notice checks and both cross-removals. The Xvfb identity test now
requires both names to print the version in ALPACA_VERSION. The retained
binary passed against its own version. Check launcher recovery on a
release version push and log the hosted packaging toolchain, manifest
digest and executable hashes for comparison. Actionlint passed.
Revert these workflow and test changes together to restore previous CI.
Keep independent exact-version verification before any release.
Codex assisted.

### 2026-12-26 | Prepare 0.1.0-alpha.2 for review

On `release/0.1.0-alpha.2` from `681926233`, set ALPACA_VERSION for the
unpublished candidate. Updated the install guide and kept the alpha.1
download clearly separate. Confirmed that the identity check rejects
the earlier executable against the new version. Require exact branch
CI, isolated package tests, redistribution review and owner approval.
Roll back by retaining the published alpha.1 directory and switching the
registration back with a current helper. Do not move its tag.
Codex assisted.

### 2026-12-27 | Verify complete alpha.2 package contents

Started `fix/alpha2-package-integrity` from `b68a3f05f670`, three commits
ahead of `develop` at `ea33c47ebb3e`. The old verifier accepted a repacked
candidate after removing the INSTALL.md row from FILES.sha256. Rebuild the
sorted inventory from the extracted application and compare the entire
manifest. Compare the packaged font notices and attribution inventory
with their checkout copies. Carry the Pomicons designer credit into
the packaged notices and keep the adapted-logo and custom-SVG rights gate.

Six manifest regression tests passed. The authenticated Linux artifact
from run 51950253903 matched all six source SFNT spans. PR #10's mapping
reproduced 10,410 slots and rejected a wrong executable and altered input.
Both command names reported 0.1.0-alpha.2. Xvfb smoke, Kitty pixels,
coexistence and input, and a private Wayland PTY and OpenGL probe passed.
The launcher fault suite passed 176 injected interruptions and I/O errors
with both helpers, including interoperability with the published alpha.1
installer. The native build guard stopped at 3,107 MiB available RAM and
83,180 MiB free disk, so application tests reused the candidate binary.

Before promotion, record passing CI and repeat the staged archive checks
for the reviewed release tip, and resolve the artwork rights and owner
approval gates. Revert the package integrity commit to roll it back.
Codex assisted with implementation and validation.

### 2026-12-27 | Limit the distributed font payload

Started `fix/alpha2-font-boundary` at `5d430c167` to reuse PR #11's
package checks. The earlier `b68a3f05f670` executable selected the bundled
Symbols face for U+E657. All four patched source test fonts carried the
same flagged Firebase slots. Removed the Symbols dependency and the
patched test inputs. A small original rectangle fixture retains private-use
shaping and font metrics coverage. The regular discovery path supplies
optional icons from installed fonts, and the renderer draws Powerline
separators. This avoids maintaining a forked font with mixed artwork terms.

The five retained SFNT hashes matched their build inputs in the earlier
candidate. The new package and fallback checks rejected that exact binary.
Eleven Python regression tests, Zig formatting and Actionlint passed.
Qualify the rebuilt executable and default and optional-font rendering on
the guarded builder and target. The history in PR #10 records the earlier
font. Revert this commit to restore the previous behavior, subject to the
original redistribution blocker. Codex assisted with implementation and
validation.
