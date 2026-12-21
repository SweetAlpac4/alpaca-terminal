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
