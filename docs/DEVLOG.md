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
