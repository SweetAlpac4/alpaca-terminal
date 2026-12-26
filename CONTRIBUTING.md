# Contributing to Alpaca Terminal

Start from develop and read [AGENTS.md](AGENTS.md), [the roadmap](ROADMAP.md)
and [the engineering log](docs/DEVLOG.md). Check for work in progress before
editing. Send changes to this repository, keeping Ghostty-specific proposals
separate and following [their guidelines](docs/CONTRIBUTING.ghostty.md).

Use feat/* for features, fix/* for corrections, perf/* for measured performance
changes, refactor/* for internal changes, docs/* for documentation, release/*
for candidates and upstream/* for imports. Keep main validated. Use one
reviewable change per Conventional Commit, such as
`test(compat): verify Kitty pixels under Xvfb`. Explain tradeoffs, affected
features, reproducible test commands, evidence and rollback. Disclose AI help
and review generated changes yourself.

Use an isolated prefix and temporary home. Run the Linux build and tests in
the README. Compare against the pinned source using BENCHMARK.md. Attach
sanitized failures and state what you could not verify. Avoid uploading
screenshots of a personal desktop, credentials, scrollback or private configs.
Update documentation alongside changes. Preserve component licenses.

## Your first change

Bug reports and proposals are welcome directly in this repository. No
upstream vouch or prior contribution is required. Read the
[code of conduct](CODE_OF_CONDUCT.md). Report vulnerabilities through
[private reporting](SECURITY.md). For other problems, include the
revision, install method, Linux version, desktop, Wayland or X11, minimal
synthetic steps, expected result and actual result. A short, sanitized
reproducer is more useful than a complete session log.

Fork the repository, clone your fork and base a topic branch on the current
`SweetAlpac4/alpaca-terminal` develop tip. For a launcher change on Linux
x86-64, install the Rust toolchain, Python 3, desktop-file-utils and strace.
From the checkout, as an ordinary user, run the following checks.

```sh
set -eu
(
  cd tools/launcher-registration
  cargo fmt --check
  cargo clippy --locked --offline -- -D warnings
  cargo build --locked --offline --release
)
python3 -B benchmarks/registration-failures.py tools/launcher-registration/target/release/alpaca-launcher
git diff --check
```

For documentation, check links, examples and release status. For native
work, follow the [guarded build](docs/BUILD.md) and the relevant
[compatibility rows](COMPATIBILITY.md). If your machine lacks headroom,
submit the focused checks you could run and identify what CI must cover.
For performance claims, use the paired [benchmark procedures](BENCHMARK.md).
Do not use a personal display for automated input or clipboard testing.

Open the PR against `develop`. Maintainers compare the test evidence with
the affected rows, review dependency and attribution changes, and require
a recovery path. The [release gates](docs/RELEASING.md) are stricter
than acceptance of a documentation fix. A release requires owner approval.

## Dependencies

Prefer existing APIs. Explain any new dependency's runtime cost, license,
maintenance and removal path. Pin tool downloads by digest and actions by
full commit. Review Dependabot updates against upstream release notes and
run affected checks before merging. Review Zig hashes, Cargo lockfiles,
shell integrations, fonts, native libraries and notices on each
[Ghostty sync](docs/UPSTREAM.md). Never carry a dependency change into a
release solely because a resolver selected it.
