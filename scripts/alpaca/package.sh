#!/usr/bin/env bash
# Stage only independently authenticated build inputs. Never install into HOME.
set -euo pipefail
export LC_ALL=C
umask 022
kind=release
if [[ ${1:-} == --rehearse ]]; then kind=rehearsal; shift; fi
[[ $# == 4 && $2 =~ ^[a-f0-9]{64}$ && $3 =~ ^[a-f0-9]{64}$ ]] || {
    echo 'Usage: package.sh [--rehearse] CI_DIR APP_SHA256 NOTICES_SHA256 NEW_STAGE' >&2
    exit 2
}
ci=$(realpath -e "$1")
dest=$(realpath -m "$4")
[[ ! -e $4 && ! -L $4 && $EUID != 0 ]] || exit 1
cd "$(dirname "$0")/../.."
revision=$(git rev-parse HEAD)
[[ -z $(git status --porcelain --untracked-files=normal) ]] || {
    echo 'Package from a clean checkout' >&2
    exit 1
}
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
# Verify private copies so extraction cannot race replacement of a download.
cp "$ci"/{app,NOTICES}.tar.gz "$tmp/"
(
    cd "$tmp"
    printf '%s  app.tar.gz\n%s  NOTICES.tar.gz\n' "$2" "$3" | sha256sum -c -
    tar xzf NOTICES.tar.gz --no-same-owner NOTICES
    tar xzf app.tar.gz --no-same-owner app/bin/alpaca-terminal \
        app/share/{applications,icons,locale,metainfo,terminfo} \
        app/share/ghostty/shell-integration app/share/dbus-1/services app/share/systemd/user
    [[ -z $(find app NOTICES ! -type d ! -type f -print -quit) ]]
)
app="$tmp/app"
notes="$tmp/NOTICES"
pin=83fb95624b0439ee660c2679b43b38c8b63769cd
source=$(cat "$notes/ALPACA_COMMIT")
[[ $source =~ ^[a-f0-9]{40}$ && $(cat "$notes/GHOSTTY_COMMIT") == "$pin" ]]
git merge-base --is-ancestor "$pin" "$source"
if [[ $kind == release ]]; then
    [[ $source == "$revision" ]] || { echo 'Wrong application revision' >&2; exit 1; }
else
    git merge-base --is-ancestor "$source" "$revision"
    git diff --exit-code --quiet "$source" HEAD -- src pkg vendor images dist build.zig build.zig.zon
    echo 'Rehearsal only. Do not distribute.' > "$app/REHEARSAL"
fi
for file in LICENSE ALPACA_VERSION build.zig.zon vendor/nerd-fonts/LICENSE src/font/res/{README.md,*.txt}; do
    cmp "$file" "$notes/$file"
done
for file in GPL-2 GPL-3 zig/LICENSE z2d-source/{COPYING,LICENSE,build.zig}; do
    [[ -s $notes/$file ]]
done
[[ -d $notes/zig-pkg && -d $notes/z2d-source/src ]]
[[ -x $app/bin/alpaca-terminal && -s $app/share/ghostty/shell-integration/zsh/.zshenv ]]
diff -qr src/shell-integration "$notes/shell-integration"
while IFS= read -r -d '' script; do
    cmp "$script" "$notes/${script#"$app/share/ghostty/"}"
done < <(find "$app/share/ghostty/shell-integration" -type f -print0)
python3 -B scripts/alpaca/verify-icons.py "$app"
cp --parents images/alpaca/README.md "$notes/"
grep -Fxq 'Name=ALpy' "$app/share/applications/io.github.SweetAlpac4.AlpacaTerminal.desktop"
ln -sT alpaca-terminal "$app/bin/alpy"
mkdir "$app/share/ghostty/themes"
cp scripts/alpaca/desktop.py docs/INSTALL.md "$app/"
cp --parents vendor/glad/{src/*.c,include/*/*.h} docs/NOTICES.md "$notes/"
cp /usr/share/common-licenses/{CC0-1.0,Apache-2.0,LGPL-2.1} "$notes/"
cp -R docs/licenses/. "$notes/licenses/"
# Link only the standard library from the packaging toolchain. Include
# its corresponding third-party inventory with the shipped executable.
rustdocs="$(rustc --print sysroot)/share/doc/rust"
mkdir "$notes/rust"
cp -R "$rustdocs"/{COPYRIGHT-library.html,licenses} "$notes/rust/"
[[ -s $notes/rust/licenses/MIT.txt && -s $notes/rust/licenses/Apache-2.0.txt ]]
crate=tools/launcher-registration
target=x86_64-unknown-linux-gnu
[[ $(rustc -vV | awk '/^host:/ {print $2}') == "$target" ]]
unset RUSTFLAGS CARGO_ENCODED_RUSTFLAGS RUSTC_WRAPPER RUSTC_WORKSPACE_WRAPPER
cargo build --manifest-path "$crate/Cargo.toml" --locked --offline --release \
    --target-dir "$tmp/build" --target "$target" -j1
install -m755 "$tmp/build/$target/release/alpaca-launcher" "$app/alpaca-launcher"
readelf -h "$app/alpaca-launcher" | grep 'Machine:.*X86-64' >/dev/null
git archive "$revision" "$crate" scripts/alpaca/{desktop.py,package.sh} | tar xf - -C "$notes"
{
    printf 'mode=%s\napplication=%s\npackaging=%s\nupstream=%s\n' "$kind" "$source" "$revision" "$pin"
    printf 'input_app_sha256=%s\ninput_notices_sha256=%s\n' "$2" "$3"
    rustc -vV
    cargo --version
    (cd "$app" && sha256sum bin/alpaca-terminal alpaca-launcher desktop.py)
} > "$notes/BUILD.txt"
mv "$notes" "$app/"
python3 -B scripts/alpaca/verify_fonts.py "$app"
if grep -arlF -e '/__w/alpaca-terminal/' -e "$PWD/" "$app/bin" "$app/share" "$app/alpaca-launcher"; then
    echo 'Found a builder path in runtime files' >&2
    exit 1
fi
epoch=$(git show -s --format=%ct HEAD)
(
    cd "$app"
    find . -type f -print0 | sort -z | xargs -0 sha256sum > "$tmp/FILES.sha256"
    mv "$tmp/FILES.sha256" .
    sha256sum --quiet -c FILES.sha256
)
# Stable archives for the same inputs and toolchains. Keep stage creation
# until after all checks so an error cannot replace a previous package.
cd "$tmp"
pack() {
    tar --sort=name --mtime="@$epoch" --owner=0 --group=0 --numeric-owner \
        --mode='u+rwX,go+rX,go-w' -C "$1" -cf - "$2" | gzip -n > "$2.tar.gz"
}
pack app NOTICES
pack . app
sha256sum app.tar.gz NOTICES.tar.gz > SHA256SUMS
mkdir -m700 "$dest"
cp app.tar.gz NOTICES.tar.gz SHA256SUMS "$dest/"
(cd "$dest" && sha256sum -c SHA256SUMS)
