# Synchronizing Ghostty

Origin is https://github.com/SweetAlpac4/alpaca-terminal.git and upstream is
https://github.com/ghostty-org/ghostty.git. The original base is Ghostty
[v1.4.0](https://github.com/ghostty-org/ghostty/releases/tag/v1.4.0)
at `83fb95624b0439ee660c2679b43b38c8b63769cd` (tag object
`ce787fc18a7782e81585beb63f0d905ccaf69284`). GitHub reported a verified
signature. Check [official downloads](https://ghostty.org/download) for stable
versions. The GitHub tip build tracks nightly changes.

For a fresh clone, add the upstream remote once and set the default push
remote to origin. Keep future upstream tags in a dedicated namespace.

```sh
git remote add upstream https://github.com/ghostty-org/ghostty.git
git config remote.pushDefault origin
git config remote.upstream.tagOpt --no-tags
version=v1.4.0
git fetch --no-tags upstream "refs/tags/$version:refs/tags/ghostty/$version"
git rev-parse "ghostty/$version^{commit}"
git verify-tag "ghostty/$version"
```

Verify the signer against a trusted key independently. Record the tag and
peeled hash before proceeding. Review release notes, security fixes, licenses,
compiler pin, dependency hashes, API headers, exported symbols and migration
cost. Build the exact tag in a clean sibling worktree with a separate prefix
and capture a fresh baseline. Start a branch such as upstream/ghostty-1.4.1
from develop. Merge the pinned commit using `git merge --no-ff --no-commit`.
Resolve deliberately and review the staged diff, especially .github workflows,
agent instructions, packaging, names, config and shell integration. Keep all
upstream automation inactive. Retain upstream docs and attribution alongside
Alpaca's own policies. Use a Conventional Commit for the merge.

Update the reference worktree pin in scripts/alpaca/build.sh and
.github/workflows/linux.yml, archive provenance in scripts/alpaca/notices.sh
and protocol compatibility version in src/build_config.zig together. Check
the tool hashes in scripts/alpaca/tools.sh and matching CI cache key.
Keep ALPACA_VERSION independent. Refresh all source references in docs.
Run the full compatibility and benchmark plan, attach raw results, update
the pin and engineering log. Merge into develop after review and promote only
validated milestones. Abort a conflicted import with `git merge --abort` or
revert a published import with `git revert -m 1 MERGE_SHA` after verifying the
first parent. Keep the last validated binary and configuration available.
Never push changes to upstream or use `git push --tags`.
