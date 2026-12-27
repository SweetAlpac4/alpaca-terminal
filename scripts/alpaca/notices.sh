#!/usr/bin/env bash
# Prepare notices beside the CI archive. Use the actual dependency tree.
set -euo pipefail
stage=$(realpath "${1:?Provide the staging directory containing app.tar.gz}")
[[ -s "$stage/app.tar.gz" && -d zig-pkg && ! -e "$stage/NOTICES.tar.gz" ]]
(cd "$stage" && sha256sum -c SHA256SUMS)
out="$stage/NOTICES"
mkdir "$out"
cp --parents LICENSE ALPACA_VERSION README.md docs/NOTICES.md build.zig.zon \
   src/font/res/{OFL.txt,README.md,MIT.txt,BSD-2-Clause.txt} vendor/nerd-fonts/LICENSE pkg/afl++/LICENSE \
   dist/linux/ghostty_nautilus.py "$out/"
cp -R src/shell-integration docs/licenses "$out/"
cp --parents src/apprt/gtk/winproto/wayland/protocols/*.xml pkg/*/build.zig.zon "$out/"
cp -R zig-pkg/z2d-* "$out/z2d-source"
# Include the corresponding library source and notices. The z2d test-only
# font binaries are available in the pinned dependency.
find "$out/z2d-source" -path '*/src/internal/test-fonts/*' -type f \
    \( -name '*.ttf' -o -name '*.ttc' \) -delete
zig_dir=$(dirname "$(command -v zig)")
mkdir "$out/zig"
(cd "$zig_dir" && cp --parents LICENSE lib/{libcxx,libcxxabi,libunwind}/LICENSE.TXT "$out/zig/")
find zig-pkg -type f \( -name wayland.xml -o -name server-decoration.xml -o -name slide.xml \
    -o -name kde-output-order-v1.xml -o -name xdg-activation-v1.xml \
    -o -name ext-background-effect-v1.xml \) -exec cp --parents -t "$out/" -- {} +
cp /usr/share/common-licenses/GPL-{2,3} "$out/"
find zig-pkg -type f \( -iname 'license*' -o -iname 'copying*' -o -iname 'notice*' \
    -o -iname 'copyright*' -o -iname 'ofl*' -o -name build.zig.zon \) \
    -exec cp --parents -t "$out/" -- {} +
git rev-parse HEAD > "$out/ALPACA_COMMIT"
printf '%s\n' 83fb95624b0439ee660c2679b43b38c8b63769cd > "$out/GHOSTTY_COMMIT"
cd "$stage"
tar czf NOTICES.tar.gz NOTICES
sha256sum app.tar.gz NOTICES.tar.gz > SHA256SUMS
sha256sum -c SHA256SUMS
