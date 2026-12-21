# Linux release procedure

Alpaca versions are independent of Ghostty. Choose MAJOR for breaking changes,
MINOR for compatible functionality and PATCH for fixes. Use alpha for experiments,
beta for feature-complete testing and rc for release candidates. The first
planned tag is `v0.1.0-alpha.1`. Do not create it while any gate is unresolved.

1. Cut release/* from a reviewed develop commit. Set ALPACA_VERSION without
   a leading v. Update CHANGELOG.md, installation and uninstall instructions,
   known limitations, COMPATIBILITY.md, BENCHMARK.md and docs/DEVLOG.md.
   Record the exact upstream tag, commit, toolchain, dependency set, build
   flags and tested release commit. Check upstream security fixes.
2. On a suitably provisioned Linux builder, compile both the unmodified pin
   and candidate. Use the Linux workflow or the scripts in README.md.
   Until the workflow is on the default branch, run the baseline script
   on the separate builder. GitHub manual dispatch depends on that branch.
   Check the workflow selected the **app** path and inspect the test logs.
   Validate the downloaded archive checksum in a fresh directory and repeat
   the smoke and identity checks against the extracted binary.
3. Check side-by-side launch, no changes to installed Ghostty, both target
   display backends, PTY, interactive shell and app behavior, image pixels,
   input, cleanup, long sessions and paired resource measurements. Resolve
   failures or hold the release. No inferring parity from unit tests.
4. Review redistribution obligations for all bundled fonts, themes, shaders,
   shell scripts, generated code and static dependencies. Inspect the archive
   for missing notices and build-host paths. The workflow runs
   `scripts/alpaca/notices.sh` to seed NOTICES.tar.gz. Verify its ALPACA_COMMIT
   and GHOSTTY_COMMIT, review src/font/res/README.md and package manifests,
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
test "$tag" = v0.1.0-alpha.1  # Change only for the next approved milestone.
test "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)"
test -z "$(git status --porcelain)"
test -s "$NOTES"
(cd "$STAGING" && sha256sum -c SHA256SUMS)
git tag -a "$tag" -F "$NOTES" HEAD
git push origin "refs/tags/$tag"
gh release create "$tag" --repo "$repo" --verify-tag --draft --prerelease \
  --title "Alpaca Terminal $tag" --notes-file "$NOTES" \
  "$STAGING/app.tar.gz" "$STAGING/SHA256SUMS" "$STAGING/NOTICES.tar.gz"
```

Download the draft into an empty directory and verify the complete checksum
manifest, including NOTICES.tar.gz. Confirm the tag resolves to the tested
commit. Publish with `gh release edit "$tag" --repo "$repo" --draft=false`
after reviewing the draft. For stable releases omit `--prerelease`.
Never move a published tag. Withdraw a faulty binary, document the incident
and issue a corrected version after validation. Restore the prior private
prefix and launcher to roll back. Ordinary pushes have no publishing rights.
