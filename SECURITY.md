# Security and privacy

Report suspected vulnerabilities, installer ownership errors and unintended
capture through [GitHub private vulnerability reporting](https://github.com/SweetAlpac4/alpaca-terminal/security/advisories/new).
If unavailable, ask SweetAlpac4 for a private channel without describing
the defect publicly. Coordinate shared defects with
[Ghostty security](https://github.com/ghostty-org/ghostty/security).

Include the release or commit, OS, backend, affected component, impact and
a minimal synthetic reproduction. Keep credentials, complete transcripts,
environment dumps, personal screenshots, shell history and private configs
out of reports and CI artifacts. Revoke exposed credentials at their issuer.
Removing a file from the latest revision leaves older copies in history.

## Support

The current alpha and `develop` receive best-effort triage. There is no
stable support period, guaranteed response time or backport commitment.
Maintainers should reproduce privately, review upstream advisories and
affected revisions, coordinate a fix and publish mitigations and verified
versions. Security or data-loss regressions block every release. Never
move a tag to replace a vulnerable build.

## Using the terminal

Verify the publisher, version and checksums before running a package.
Install only into a new directory owned by you. Use a trusted PATH and
never run per-user registration with sudo. Review commands, includes,
shell hooks and desktop IDs before importing settings. Separate XDG
paths keep defaults apart. They do not sandbox child processes.
Scrollback, shell history, clipboard managers, crash reports and terminal
recorders may retain sensitive output. Reproduce bugs with test data.
