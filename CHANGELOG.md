# Changelog

## 0.1.0-alpha.2 — unpublished candidate

- Verify the version under both command names and allow only the five
  reviewed JetBrains Mono and Noto faces in the Linux executable. Extra
  prompt icons use fonts already installed by the user. Native Powerline
  separators, emoji and the Ghostty 1.4.0 engine remain available.

- Adopted the display name ALpy and the short `alpy` command. The original
  `alpaca-terminal` command, configuration directory and desktop ID stay
  compatible. The published alpha.1 keeps its original name and icon.

- Updated the Linux application and launcher icons and the README logo
  with a mint terminal frame and independent grayscale alpaca mascot.

- New Linux x86-64 archive staging includes the precompiled Rust launcher
  helper as the default for optional registration. Python remains available
  for recovery. Both helpers preserve edited link targets. Packaging records
  source revisions, runtime hashes, notices and an internal file manifest.
- Limited blink scheduling to cursor states where a tick can change
  the frame. See the [scope of the measurements](BENCHMARK.md#day-3-session-2).

- Added a developer-only Rust VT replay tool with C signature and schema
  checks, bounded PTY replies and paired C API fixtures in Linux CI.
  No application or SDK change in the published alpha.

## 0.1.0-alpha.1 — experimental Linux prerelease

- Established the Linux project from Ghostty 1.4.0 with original history,
  MIT attribution and separate validation workflows.
- Added a source audit, build resource checks and tests that verify terminal
  protocol responses and rendered pixels.
- Introduced `alpaca-terminal`, a dedicated GTK app ID and icon, an isolated
  configuration directory and a reversible per-user launcher. Reusing
  Ghostty settings requires an explicit copy into the new directory.
- Compared Linux desktop behavior and resource use with the reference build.
  See [compatibility](COMPATIBILITY.md) and [measurements](BENCHMARK.md).
- Added isolated Intel Wayland and XWayland tests for opacity, Kitty image
  replacement and animation, tab and split cleanup, memory retention and
  private launcher rollback. The development builds retain memory after
  repeated surface closure. Longer trials remain open for beta.

The [application archive](docs/INSTALL.md) excludes the SDK and theme
collection. Use local themes. The longer XWayland test wrapper failed
after recording successful child exits. Its shorter rerun passed. Full
workflow, stability and physical display coverage remain incomplete.
