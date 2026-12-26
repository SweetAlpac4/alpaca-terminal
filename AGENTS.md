# Alpaca Terminal | Project Theseus

Read this file, [ROADMAP.md](ROADMAP.md) and [docs/DEVLOG.md](docs/DEVLOG.md)
before nontrivial work. Check the current branch, status and applicable local
instructions. Leave unrelated user files and installed terminals alone.

**Evolve, don't regress.** Maintain a native Linux terminal using Ghostty.
Keep the proven Zig VT engine, renderer, PTY and GTK frontend through Phase 1.
Rust needs an independently testable boundary and evidence of benefit.
No web runtimes, speculative rewrites, background services or gratuitous dependencies.

## Safe development

- Target Ubuntu 26.04.1, Intel N100 (4 cores), integrated Intel graphics,
  8 GB physical RAM, Zsh and Powerlevel10k. Detect Wayland or X11 on each host.
- Check MemAvailable, swap, free space and CPU/cgroup limits before builds.
  Use the resource guard in scripts/alpaca. Run one heavy task at a time.
  Back off on sustained memory pressure. Avoid privileged changes, deleting
  caches or touching Ghostty's settings, clipboard or display during tests.
- Build the exact pinned upstream in isolation before behavioral changes.
  Preserve features and visual quality. Run formatting, engine and integration
  tests, verify desktop identity and child cleanup, and check actual Kitty
  pixels. Exercise both backends and affected rows of COMPATIBILITY.md.
- Apply [milestone gates](docs/RELEASING.md). Alpha needs verified core
  behavior, coexistence, CI, reversible installation, attribution, checked
  artifacts and disclosed limits. Critical functionality, security or data
  loss regressions block every release. Carry noncritical open investigations
  into beta. Require broad platform and maintenance evidence for stable.
- For performance claims require equivalent paired trials, raw data, medians
  and variability. Investigate recurring slowdowns, wakeups, PSS/USS growth
  and leaks. Never treat RSS or GPU reservations as USS.

## Repository

- Keep validated milestones on main. Integrate on develop. Start scoped work
  on feat/*, fix/*, perf/*, refactor/*, docs/*, release/* or upstream/*.
  Use atomic Conventional Commits and document how to revert each change.
- Preserve upstream history, MIT attribution and all component notices.
  Follow docs/UPSTREAM.md. Never force push or mirror upstream tags.
- Use independent SemVer and docs/RELEASING.md. First planned version is
  v0.1.0-alpha.1. Require validated artifacts, annotated tags and explicit
  release authorization. Mark alpha, beta and RC as prereleases.
- After each milestone update docs/DEVLOG.md with branch, tested commit,
  decisions, changes, tests, actual measurements, limitations and next step.
  Update README, architecture, roadmap, compatibility, benchmark, changelog
  and procedures when relevant. Distinguish planned, tested and shipped work.
- Upstream contributor policies are archived in docs for reference when
  working with Ghostty. Follow this repository's CONTRIBUTING.md here.

## Developer VT tool

Use scripts/alpaca/rust-vt.sh with a verified matching private SDK for
tools/vt-harness changes. The [tool guide](tools/vt-harness/README.md)
covers CI reuse and ABI review. Keep Rust out of the shipping terminal
unless a separate migration clears its evidence gate.
