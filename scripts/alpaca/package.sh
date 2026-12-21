#!/usr/bin/env bash
# Assemble a private application from the tested prefix and reviewed notices.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
src=$(realpath "${1:?extracted CI app prefix}")
notices=$(realpath "${2:?extracted NOTICES directory}")
dest=${3:?new staging directory}
mkdir "$dest"
dest=$(realpath "$dest")
app="$dest/app"
cd "$root"
cmp LICENSE "$notices/LICENSE"
cmp ALPACA_VERSION "$notices/ALPACA_VERSION"
[[ $(git rev-parse HEAD) == "$(cat "$notices/ALPACA_COMMIT")" ]]
[[ $(cat "$notices/GHOSTTY_COMMIT") == 83fb95624b0439ee660c2679b43b38c8b63769cd ]]
mkdir -p "$app/share/ghostty/themes"
(
    cd "$src"
    cp -a --parents bin/alpaca-terminal share/{applications,icons,locale,metainfo,terminfo} \
        share/ghostty/shell-integration share/dbus-1/services share/systemd/user "$app/"
)
cp scripts/alpaca/desktop.py docs/INSTALL.md "$app/"
cp -a "$notices" "$app/NOTICES"
[[ -z $(find "$app" -type l -print -quit) ]]
[[ -x "$app/bin/alpaca-terminal" && -s "$app/share/ghostty/shell-integration/zsh/.zshenv" ]]
if LC_ALL=C grep -arlF '/__w/alpaca-terminal/' "$app/bin" "$app/share"; then
    echo "Found a builder path in runtime files" >&2
    exit 1
fi
cd "$dest"
tar czf app.tar.gz app
tar czf NOTICES.tar.gz -C "$app" NOTICES
sha256sum app.tar.gz NOTICES.tar.gz > SHA256SUMS
sha256sum -c SHA256SUMS
