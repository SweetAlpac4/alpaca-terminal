# Launcher acceptance on Intel N100

The package was staged twice at 24484467c in rehearsal mode. The files
listed in SHA256SUMS are private build outputs, omitted here. BUILD.txt
identifies the verified cursor application and toolchain. Both archives
matched between runs. The tested application reports alpha.1 because the
development version has not changed. This is a different executable from
the published alpha. Compare hashes before reusing any result.

Use the [paired procedures](../../BENCHMARK.md#packaged-launcher-rehearsal)
with 12 pairs. The registration log omits the local device number and
free disk field. All operation samples are retained. For each phase sum
the wall and CPU samples within a row and take the maximum of sampled
memory for the helper. Group by helper and phase. Pair by pair number.
For the control, build both helpers from c377e4b69 and 6617c6a34 using
the same flags. Call run_trial in registration-timing.py with old and new
helper paths in place of the Python and Rust arms, once per language.
The Python helper ran under Python 3.14.4 with -B. Use the same prefix
pair and fresh directories. timed.jsonl measures local archive through
registration with a blocking wait. A preliminary timeout-polling probe
was discarded because its wait intervals quantized completion time.

The menu records cover Xvfb, private Wayland and XWayland in that order.
The opacity logs come from the full native.py one-cycle fixture at
5eea037bd. The focus logs use cursor-transitions.py and the extracted
rehearsal executable. The first Wayland attempt timed out waiting for
the first PTY to receive x after closing the second tab in pair 2. The
unmodified repeat and XWayland run completed. Preserve the partial run
when investigating intermittent key delivery. See the [session
commands](../n100-20261223-session2/README.md) for private compositor
setup. Use the pinned Ghostty executable as the reference for these runs.
