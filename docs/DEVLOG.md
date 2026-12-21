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
