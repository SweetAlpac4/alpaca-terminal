# Alpaca Terminal experimental Linux alpha

Use Ubuntu 26.04 x86-64 with a graphical session, desktop OpenGL 4.3+,
EGL, GTK 4.18+, libadwaita 1.7+, gtk4-layer-shell, Wayland client,
X11, Fontconfig, FreeType, HarfBuzz and GLib. Python 3 and desktop-file-utils
are needed for optional launcher registration. Keep the entire prefix
private. Never overlay the system or Ghostty installation.

Download app.tar.gz, NOTICES.tar.gz and SHA256SUMS from the same release
into a new directory. The app already includes the notices. Run from that
directory and stop on any error.

```bash
set -eu
sha256sum -c SHA256SUMS
prefix="$HOME/.local/opt/alpaca-0.1.0-alpha.1"
mkdir -p "$HOME/.local/opt"
mkdir "$prefix"
tar xzf app.tar.gz -C "$prefix" --strip-components=1
"$prefix/bin/alpaca-terminal" +version
"$prefix/bin/alpaca-terminal"
```

For an optional menu entry and ~/.local/bin link, use a path without
spaces. Close test windows before switching versions. Use the same prefix
variable as above.

```bash
python3 "$prefix/desktop.py" install "$prefix"
```

To uninstall the registration, run the following before moving the prefix.

```bash
python3 "$prefix/desktop.py" uninstall "$prefix"
```

Remove only that version's private directory when finished. For rollback
register the previous prefix again. Settings are retained. Back them up
before upgrading. The app reads
`$XDG_CONFIG_HOME/alpaca-terminal/config.ghostty` with ~/.config as the
default config root. Use your own theme files in alpaca-terminal/themes.
The third-party theme collection is omitted. Review class overrides,
includes and asset paths before copying settings. Never link the two
configuration directories.

Based on Ghostty v1.4.0 at 83fb95624b0439ee660c2679b43b38c8b63769cd.
See NOTICES for licenses and sources. Experimental software. Keep a
working fallback and review the release notes before use.
