# Per-user launcher registration

The source checkout offers a standalone x86-64 Linux helper for a trusted
private ALpy prefix. It shares the install and uninstall layout with
`scripts/alpaca/desktop.py` and the published alpha. The published alpha.1 uses Python.
New packages use the precompiled native helper by default for optional
registration. Keep Python for recovery. The native helper has no Cargo
dependencies and builds separately from the app. For verified downloads
use the [installation guide](../../docs/INSTALL.md). For source builds
use the following commands as an ordinary user.

```sh
cargo build --manifest-path tools/launcher-registration/Cargo.toml --release --locked --offline
helper=tools/launcher-registration/target/release/alpaca-launcher
"$helper" install "$prefix"
"$helper" uninstall "$prefix"
```

Run as the desktop user without sudo, with the same absolute prefix, HOME and
XDG_DATA_HOME for every step. Installation needs `desktop-file-validate`
in PATH. The executable needs the GNU Linux loader, libc and libgcc_s.
Use a local filesystem that supports advisory directory locks, hard links
and directory fsync, with procfs available. A user-supplied HOME or XDG
data root may resolve through a symlink. The helpers reject symlinked
managed directories beneath those roots.

## Recovery

- After an interrupted install, retry `install` with the same prefix and
  environment. To cancel, run `uninstall`. A duplicate refusal with all
  matching files present means the installation already finished.
- After an interrupted uninstall, retry `uninstall` to finish. The
  remaining matching desktop entry identifies the prefix and can also be used
  to restore missing links with `install`. If all files are already gone,
  removal finished.
- If the helper reports a mismatch, inspect the reported registration
  before changing anything. A link with no desktop entry can come from
  the alpha helper, manual deletion, or a changed XDG_DATA_HOME. Restore
  the original environment first. If the desktop entry is truly missing,
  remove the symlink manually only after verifying it points exactly to
  the intended private binary. An interrupted update can leave the hidden
  `.alpaca-terminal-registration` staging directory under `applications`.
  Leave unfamiliar contents in place and resolve the conflict before retrying.
- To switch versions, uninstall using the old prefix while it still exists
  and then install using the new one. Reverse the order of prefixes to
  roll back. The current Python helper can perform every recovery described here.

The helpers lock HOME and the applications directory, pin managed directory
descriptors, validate a private staged entry, and publish it without
replacement. They install the command links after the desktop entry and
remove them before the entry. ALpy adds `alpy` beside the historical
`alpaca-terminal` link. The new helpers detect the older single-link
layout from its template. Use them for upgrades in either direction.
The original alpha helper cannot manage two-link registrations.
Each visible mutation is individually atomic. Interruption can leave a
partial matching registration and there is no cross-filesystem atomic transaction. The
tests cover interruption and I/O failures during the operation. Filesystem
behavior after sudden power loss and concurrent edits by unrelated tools
(including the original alpha helper) is outside the verified recovery
contract.

## Checks

```sh
python3 -B benchmarks/registration-failures.py "$helper"
python3 -B benchmarks/registration.py "$previous" "$prefix" --helper "$helper"
scripts/alpaca/x11.sh python3 -B benchmarks/registration-menu.py "$helper" "$prefix"
```

Use disposable profiles and verified application artifacts. Pass
`--legacy /path/to/alpha/desktop.py` to the fault suite to check legacy
interoperation. See the [paired results](../../BENCHMARK.md#launcher-registration).
