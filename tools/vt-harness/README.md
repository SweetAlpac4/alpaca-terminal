# Offline VT compatibility harness

Developer-only binary for x86_64-unknown-linux-gnu. It uses the Linux
libghostty-vt SDK built from Ghostty
`83fb95624b0439ee660c2679b43b38c8b63769cd` or the matching Alpaca
`b7c6862cc28a7eb697b0d3e299292a02d5da4846`. No Cargo dependencies.
The SDK is **absent** from the public application archive.

## Reproduce

Use the project root, Rust with Cargo, rustfmt and Clippy, GCC with
C2x support, binutils, diff and Python 3.11+. Use a trusted prefix kept
at a fixed path. While [CI run 50825308599](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/50825308599)
is retained, download just one copy and verify the inner archive.

```bash
set -eu
sdk=$(mktemp -d)
gh run download 50825308599 -n app-linux-x86_64 -D "$sdk"
(
  cd "$sdk"
  echo "10bfa45a8939a681b66c7eb7ef46df7af7e58ee701afb2761d678ddc68e51561  app.tar.gz" | sha256sum -c -
  tar xzf app.tar.gz app/include app/lib
)
export GHOSTTY_VT_PREFIX="$sdk/app"
scripts/alpaca/rust-vt.sh "$GHOSTTY_VT_PREFIX"
printf 'ABC\033[6n' | tools/vt-harness/target/debug/alpaca-vt-harness --stdin
```

With CARGO_TARGET_DIR set, use that directory instead of tools/vt-harness/target.
After artifact expiry, use the matching private baseline or CI prefix, or
run the normal Linux workflow on a provisioned builder. Do not compile
Zig on the N100. The Rust-only workflow dispatch takes a successful
`sdk_run` plus independently verified `sdk_sha256` for its inner archive.
Keep both empty for a full build. The normal Linux application job also
runs the Rust checks against its own SDK.

The default fixture reports zero-based cursor coordinates and hex PTY
replies in JSON. The example above returns cursor [3,0] and reply
`1b5b313b3452`. Stdin mode accepts at most 65,536 bytes on an 80×24
terminal. Errors and excess replies produce a nonzero exit. Use synthetic
captures. No raw terminal output is echoed.

## Scope and upgrades

Read [the integration boundary](../../ARCHITECTURE.md#offline-rust-vt-harness).
Only use trusted native binaries. The verifier loads the library to read
its schema. Header and schema checks cannot authenticate a binary.
Rebuild the harness when moving the prefix. Do not override its loader
path with another SDK. For a new pin review the installed headers, exported
symbols, feature flags, C layouts, callback contract and failing fixtures
before changing the hashes. Never infer ABI compatibility from the SONAME.

## Scrollback experiment

The source on the M2 feature branch adds a synthetic history benchmark and
fixtures for plain, VT and HTML output. The C adapter constructs a selection
with the verified SDK headers. Rust borrows the terminal exclusively for the
lifetime of the formatter and caps streamed output at 32 MiB. If the sink
fails or panics, partial output is invalid. The app has no runtime hooks for
this experiment. The benchmark writes timings and counts only.

After the SDK and the usual checks above are verified, use a release build
for paired measurements. Run from the repository root with new output
paths.

```sh
export CARGO_BUILD_JOBS=1
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$PWD/tools/vt-harness/target}"
cargo build --manifest-path tools/vt-harness/Cargo.toml --release --locked --offline
bench="$CARGO_TARGET_DIR/release/alpaca-vt-harness"
python3 -B benchmarks/scrollback.py "$bench" "$GHOSTTY_VT_PREFIX" resident.jsonl
python3 -B benchmarks/scrollback.py "$bench" "$GHOSTTY_VT_PREFIX" compressed.jsonl --compressed
```

See [measurements](../../BENCHMARK.md#m2-offline-scrollback) for what the
comparison covers. The C fixture checks synthetic OSC 133 events, optional
command and status fields, and an OSC 7 working-directory report. The
experiment does not collect commands or save real scrollback.
