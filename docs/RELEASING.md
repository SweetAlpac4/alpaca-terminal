# Linux release procedure

Alpaca versions are independent of Ghostty. Choose MAJOR for breaking changes,
MINOR for compatible functionality and PATCH for fixes. Use alpha for experiments,
beta for feature-complete testing and rc for release candidates. The published
alpha.1 tag is immutable. The current unpublished candidate is 0.1.0-alpha.2. Critical functional, security or data-loss
regressions block every milestone. Stop when a required check lacks evidence.

## Cumulative gates

- **Alpha** requires a successful application build and mandatory CI for the
  exact commit, working core features, independent executable and config,
  safe coexistence, reversible installation, distribution licenses and
  attribution, verified final files and SHA-256 sums, and public limitations.
  Review unresolved issues for severity before releasing. Noncritical
  investigations can remain open if documented.
- **Beta** adds comprehensive daily app coverage, broader desktop integration,
  paired performance characterization, investigation of retained memory,
  resolution of confirmed leaks and extended stability tests.
- **Stable** adds comprehensive supported-platform coverage, long-term
  stability, mature packages and upgrade paths, established regression tests
  and documented upstream sync, support and maintenance guarantees.

## Candidate procedure

1. Cut release/* from a reviewed develop commit. Set ALPACA_VERSION without
   a leading v. Update CHANGELOG.md, installation and uninstall instructions,
   known limitations, COMPATIBILITY.md, BENCHMARK.md and docs/DEVLOG.md.
   Record the exact upstream tag, commit, toolchain, dependency set, build
   flags and tested release commit. Check upstream security fixes.
2. On a suitably provisioned Linux builder, compile both the unmodified pin
   and candidate. Use the Linux workflow or the scripts in [BUILD.md](BUILD.md).
   The Linux workflow is on main. For baseline dispatch select the
   baseline input and leave both SDK fields empty. A Rust-only dispatch
   cannot qualify an application release.
   Check the workflow selected the **app** path and inspect the test logs.
   Validate the downloaded archive checksum in a fresh directory and repeat
   the smoke and identity checks against the extracted binary.
3. For alpha verify core PTY, input, image pixels, config isolation, child
   exit, launch alongside the pin and private install and removal on the
   extracted payload. Use the existing isolated baseline when its exact pin,
   flags and provenance still match. Retain earlier observations with build
   labels. For beta and stable require the additional gates above.

4. Review redistribution obligations for all bundled fonts, themes, shaders,
   shell scripts, generated code and static dependencies. Inspect the archive
   for missing notices and build-host paths. The workflow runs
   `scripts/alpaca/notices.sh` to seed NOTICES.tar.gz. Verify its ALPACA_COMMIT
   and GHOSTTY_COMMIT, review src/font/res/README.md, the [glyph inventory](NOTICES.md#embedded-faces-and-symbol-sources) and package manifests,
   and complete the inventory before freezing the checksums. Include license text, any
   required corresponding source and complete notices. A CI archive by itself
   is a test build. Never redistribute an unchecked archive.
5. Fast-forward main only to the validated release commit. Verify its checks,
   executable version, tag absence, signed-off evidence and checksums again.
   Prepare notes covering changes, base revision, compatibility, performance
   and methodology, limitations, installation, rollback and license details.
   Use the following only for an approved, fully validated prerelease.

```bash
set -eu
repo=SweetAlpac4/alpaca-terminal
tag="v$(cat ALPACA_VERSION)"
test "$tag" = v0.1.0-alpha.2  # Only after explicit approval.
test "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)"
test -z "$(git status --porcelain)"
test -s "$NOTES"
(cd "$STAGING" && sha256sum -c SHA256SUMS)
git tag -a "$tag" -F "$NOTES" HEAD
git push origin "refs/tags/$tag"
gh release create "$tag" --repo "$repo" --verify-tag --draft --prerelease \
  --title "ALpy $tag" --notes-file "$NOTES" \
  "$STAGING/app.tar.gz" "$STAGING/SHA256SUMS" "$STAGING/NOTICES.tar.gz"
```

Download the draft into an empty directory and verify the complete checksum
manifest, including NOTICES.tar.gz. Confirm the tag resolves to the tested
commit. Publish with `gh release edit "$tag" --repo "$repo" --draft=false`
after reviewing the draft. For stable releases omit `--prerelease`.
Never move a published tag. Withdraw a faulty binary, document the incident
and issue a corrected version after validation. Restore the prior private
prefix and launcher to roll back. Ordinary pushes have no publishing rights.

## Stage an application archive

Use a fresh, clean checkout at the exact tested revision on GNU/Linux
x86-64. Verify the Actions artifact digest against the successful build
run, extract the outer zip into CI_TREE and read APP_SHA and NOTICES_SHA
from that verified manifest. Use a trusted Rust toolchain with Cargo and
its matching standard library copyright and license files, GNU tar,
coreutils, binutils, desktop-file-utils, Python 3.12+ and common-licenses.
Record the toolchain, system package versions and build flags. The CI
package job is a registration check. It publishes no release.

```sh
set -eu
scripts/alpaca/package.sh "$CI_TREE" "$APP_SHA" "$NOTICES_SHA" "$STAGING"
python3 -B scripts/alpaca/check-package.py "$STAGING"
review=$(mktemp -d)
tar -xzf "$STAGING/NOTICES.tar.gz" -C "$review" --no-same-owner
diff -qr docs/licenses "$review/NOTICES/licenses"
cmp docs/NOTICES.md "$review/NOTICES/docs/NOTICES.md"
```

Repeat in a second new directory and compare manifests. Inspect BUILD.txt,
FILES.sha256, linked libraries, shell sources, fonts, artwork permissions
and all licenses. Re-extract and repeat the full runtime, identity, input,
launcher, fallback and rollback checks on the target. A matching digest
checks integrity only. Authenticate the run and source independently.
Verify the drafted files against the local checksums before publication.

For alpha.2, run `python3 -B scripts/alpaca/font-fallback.py /absolute/path/to/bin/alpaca-terminal`
on the extracted application. This uses a private Fontconfig configuration
to check built-in text, emoji and Powerline separators and to verify that
installing a local font restores its private-use glyph. The packaged
executable must match the five-face allowlist, and the archive must contain
no standalone font files. Review the applicable copyright and license
notices alongside those checks.

For development only, both scripts accept `--rehearse` for a verified
ancestor with matching application sources. That archive carries a
REHEARSAL file and both revisions. Never publish it or substitute its
test results for release validation.
