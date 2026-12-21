#!/usr/bin/env bash
# Install pinned build tools into a new private directory on Linux x86-64.
set -euo pipefail
[[ $(uname -sm) == 'Linux x86_64' ]]
dir=${1:?pass a new directory for Zig and Blueprint}
mkdir "$dir"
cd "$dir"
zig="zig-x86_64-linux-0.17.0"
bp=blueprint-compiler-0.20.4
curl --retry 3 -fsSLO "https://ziglang.org/download/0.17.0/$zig.tar.xz"
curl --retry 3 -fsSLO "https://download.gnome.org/sources/blueprint-compiler/0.20/$bp.tar.xz"
sha256sum --check <<SUM
1cbe9df9f27e6b78d14ccbca43b6703a404ef79ef1c463de901d7f088d4e2026  $zig.tar.xz
1f1ecc84bcd698902d422f7de83d39229a209dd3016f6d2c3b0ed0ab123f6891  $bp.tar.xz
SUM
tar xf "$zig.tar.xz"
tar xf "$bp.tar.xz"
meson setup build "$bp" --prefix="$PWD/blueprint"
meson compile -C build -j1
meson install --no-rebuild -C build
"$PWD/$zig/zig" version
"$PWD/blueprint/bin/blueprint-compiler" --version
printf 'Add to PATH %s/%s:%s/blueprint/bin\n' "$PWD" "$zig" "$PWD"
