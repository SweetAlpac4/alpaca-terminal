# Changelog

## Unreleased

- Established the Linux project from Ghostty 1.4.0 with original history,
  MIT attribution and separate validation workflows.
- Added a source audit, build resource checks and tests that verify terminal
  protocol responses and rendered pixels.
- Introduced `alpaca-terminal`, a dedicated GTK app ID and icon, an isolated
  configuration directory and a reversible per-user launcher. Reusing
  Ghostty settings requires an explicit copy into the new directory.
- Compared Linux desktop behavior and resource use with the reference build.
  See [compatibility](COMPATIBILITY.md) and [measurements](BENCHMARK.md).

The first planned milestone is v0.1.0-alpha.1. No Alpaca release is available.
