# Changelog

## Unreleased

- Added the Linux GTK Alpaca Recall preview. Opt in per pane to search
  observed PTY text from ordinary commands in directly integrated Zsh,
  inspect execution metadata and copy the selected result. The explicit
  wrapper remains available for private-pipe capture.

- Updated the Linux application and launcher icons and the README logo
  with the mint terminal frame and grayscale Mayrell artwork.

- Added recoverable per-user launcher registration and an optional native
  Rust helper for x86-64 Linux. The Python installer and existing layout
  remain supported.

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
