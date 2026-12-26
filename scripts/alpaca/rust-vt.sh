#!/usr/bin/env bash
# Run only against a trusted, extracted CI SDK or a matching local build.
set -euo pipefail
export GHOSTTY_VT_PREFIX
GHOSTTY_VT_PREFIX=$(realpath "${1:?provide an SDK prefix}")
cd "$(dirname "$0")/../../tools/vt-harness"
export CARGO_BUILD_JOBS=1
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$PWD/target}"
export LD_LIBRARY_PATH="$GHOSTTY_VT_PREFIX/lib"
rustc --version
cargo fmt --all --check
cargo clippy --locked --offline --all-targets -- -D warnings
cargo test --locked --offline -- --test-threads=1
cargo build --locked --offline
python3 -B verify.py "$GHOSTTY_VT_PREFIX" "$CARGO_TARGET_DIR/debug/alpaca-vt-harness"
