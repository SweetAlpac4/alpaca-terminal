# Install ALpy for one user

The [published v0.1.0-alpha.1](https://github.com/SweetAlpac4/alpaca-terminal/releases/tag/v0.1.0-alpha.1)
is called Alpaca Terminal. It runs from its own directory. Its optional
menu helper uses Python. The unpublished 0.1.0-alpha.2 candidate includes a precompiled Rust helper and Python
recovery. Neither package requires a compiler, Cargo, Zig, a system
service or sudo. Keep a working terminal available during upgrades.

## Requirements

Use a graphical Ubuntu 26.04 x86-64 session with desktop OpenGL 4.3+,
EGL, GTK 4.18+, libadwaita 1.7+, gtk4-layer-shell, Wayland client, X11,
Fontconfig, FreeType, HarfBuzz and GLib. On Ubuntu the relevant runtime
packages include `libegl1`, `libgtk-4-1`, `libadwaita-1-0`,
`libgtk4-layer-shell0`, `libwayland-client0`, `libx11-6`,
`libfontconfig1`, `libfreetype6`, `libharfbuzz0b` and `libglib2.0-0t64`.
Use the distribution's graphics driver and fonts. Verify packages with
your distribution if a loader reports a missing library.

Extraction uses GNU tar, gzip and coreutils. Menu registration needs
`desktop-file-validate` from desktop-file-utils. Use a trusted PATH, a
local filesystem with hard links, advisory locks and directory fsync,
and mounted procfs. The native helper uses the GNU loader, libc and
libgcc_s. Python 3 is needed only for the fallback or alpha.1 registration.

## Prompt icons

The alpha.2 package supplies JetBrains Mono for text, Noto Emoji and
Ghostty's built-in geometric Powerline separators. More specialized
private-use icons need a font that supplies those codepoints. ALpy searches
the fonts visible to Fontconfig. To select an independently installed
font explicitly, add its family to the ALpy configuration, for example
`font-family = MesloLGS NF` if that is the installed family, and open
a new window. Use `alpy +list-fonts` to confirm the available names.
Prompts with unavailable icons can also use their plain Unicode modes.

## Verify and extract

Download `app.tar.gz`, `NOTICES.tar.gz` and `SHA256SUMS` from **one**
trusted release into a new directory. Check the repository, version,
tag and asset digests before running anything. Checksums detect changed
files. A checksum supplied by an untrusted mirror cannot authenticate
that mirror. For alpha.1, verify the manifest itself against the recorded
release digest, then use the same shell for the following steps.

```sh
set -eu
printf '%s  SHA256SUMS\n' b42213b156e79bc58cde351d1fa2b0023bc0cb31b206eea0f18a8c2e4a6c9bbf | sha256sum -c -
sha256sum -c SHA256SUMS
version=0.1.0-alpha.1
```

For the alpha.2 review package, use the same checks with its independently
obtained manifest digest and set `version=0.1.0-alpha.2`. The alpha.1 digest
and version above apply only to the published release. Choose a new, permanent path without spaces.
Check that your home and installation parent are yours and resolve to
a private location. Never overlay /usr, /usr/local, ~/.local or a Ghostty
tree. Do not merge the app's share directory into XDG_DATA_DIRS.

```sh
set -eu
prefix="$HOME/.local/opt/alpaca-$version"
mkdir -p "$HOME/.local/opt"
mkdir -m 700 "$prefix"
tar xzf app.tar.gz -C "$prefix" --strip-components=1 --no-same-owner
if [ "$version" != 0.1.0-alpha.1 ]; then
  (cd "$prefix" && test ! -e REHEARSAL && sha256sum --quiet -c FILES.sha256)
fi
"$prefix/bin/alpaca-terminal" +version
```

Stop on any error. Do not register or reuse a partial extraction.
Compare the version to the release, then start `"$prefix/bin/alpaca-terminal"`.
New ALpy packages also provide `"$prefix/bin/alpy"`.
The private prefix includes licenses and sources in NOTICES. Keep the
prefix intact while registered.

## Optional launcher

Close the test window. Run **one** install command. A new package with
the verified native helper uses the following by default.

```sh
"$prefix/alpaca-launcher" install "$prefix"
```

For **alpha.1** or explicit Python fallback in a newer package, run this
instead. The alpha.1 helper predates transactional recovery. Never run
it concurrently with another registration.

```sh
python3 "$prefix/desktop.py" install "$prefix"
```

The ALpy installer creates `~/.local/bin/alpy` and
`~/.local/bin/alpaca-terminal` pointing at the same executable. The
original alpha only registers the long name. Never use the old alpha
helper on a new prefix. It cannot manage the second link. If a command
already belongs to another program, leave it untouched and use the
private executable directly. Both versions use the same menu entry in
`${XDG_DATA_HOME:-$HOME/.local/share}/applications` named
`io.github.SweetAlpac4.AlpacaTerminal.desktop`. Use the same HOME,
XDG_DATA_HOME and absolute prefix for removal. Registration refuses
conflicting files. It does not change PATH or enable a service.

## Upgrade and rollback

Keep both verified directories. Back up your settings, close ALpy
windows and verify the new executable before switching. For a newer
package with a verified native helper, set `old` to the actual previous
path and `prefix` to the new path. The new helper can remove a matching
alpha.1 registration. Run the second command only after the first succeeds.

```sh
old="$HOME/.local/opt/alpaca-0.1.0-alpha.1"
"$prefix/alpaca-launcher" uninstall "$old" &&
  "$prefix/alpaca-launcher" install "$prefix"
```

To roll back after a completed switch, keep both paths in place and run

```sh
"$prefix/alpaca-launcher" uninstall "$prefix" &&
  "$prefix/alpaca-launcher" install "$old"
```

The two operations are separate. If interrupted, inspect the current
registration before continuing. With the new helper, retry the interrupted
operation against the same prefix. A matching desktop entry with missing links can be
completed by install or removed by uninstall. Duplicate refusal may mean
both files are already present. If installation failed after removing the
old registration, finish removing any matching partial new entry, then
register the old prefix. The current Python helper supports the same
operations. Stop on a mismatch. Preserve user edits and follow the
[recovery guide](https://github.com/SweetAlpac4/alpaca-terminal/blob/develop/tools/launcher-registration/README.md)
for stale links or staging conflicts. Power-loss recovery and unrelated
tools modifying files concurrently are outside the tested guarantees.

## Remove the launcher

Use the registered prefix. Choose the native command for a newer package
or the Python command for alpha.1 or fallback.

```sh
"$prefix/alpaca-launcher" uninstall "$prefix"
```

```sh
python3 "$prefix/desktop.py" uninstall "$prefix"
```

After successful removal, delete only the version directory you no longer
need. If you never registered it, close the app and remove that directory.
Settings stay at `${XDG_CONFIG_HOME:-$HOME/.config}/alpaca-terminal`.
Use `config.ghostty` and your own files in `themes/`. Review copied class
settings, includes, commands and paths. Never link the Ghostty and Alpaca
configuration directories. Based on Ghostty v1.4.0 at
`83fb95624b0439ee660c2679b43b38c8b63769cd`.
