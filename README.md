<img src="images/alpaca/128.png" width="88" alt="A woolly alpaca beside a mint shell prompt">

# ALpy

ALpy is a native Linux terminal built on [Ghostty 1.4.0](https://github.com/ghostty-org/ghostty/tree/83fb95624b0439ee660c2679b43b38c8b63769cd) that you can install alongside Ghostty with its own launcher and settings.

**Experimental · Ubuntu 26.04 x86-64**

The published [0.1.0-alpha.1](https://github.com/SweetAlpac4/alpaca-terminal/releases/tag/v0.1.0-alpha.1)
is named **Alpaca Terminal**. The shorter name, `alpy` command, new icon
and precompiled registration helper are under review for **0.1.0-alpha.2**.
There is no alpha.2 download yet.

[Install and roll back](docs/INSTALL.md) · [Compatibility](COMPATIBILITY.md) · [Build](docs/BUILD.md) · [Report a bug](https://github.com/SweetAlpac4/alpaca-terminal/issues/new/choose)

![ALpy running Zsh with a mint prompt, version output and six Rosé Pine colors](docs/images/alpy-preview.png)

*Development build [5bfa3aebb](https://github.com/SweetAlpac4/alpaca-terminal/pull/6)
in a temporary GTK session. Its version string still says alpha.1.
The [published alpha](docs/images/alpha-1.png) uses the original name.
Both examples use a local palette.*

## Why try it?

- Keep your existing terminal. The app uses a separate executable, desktop ID and configuration directory.
- Use tabs, split panes, Unicode text, font ligatures and Kitty graphics with Ghostty's native GTK, Zig and OpenGL stack.
- Keep versions side by side. Each directory contains its own runtime resources, shell integration, terminfo and notices. Removing the app leaves settings in place.

## Run the published alpha

Use a Linux desktop with GTK 4.18+, libadwaita 1.7+, gtk4-layer-shell,
EGL and OpenGL 4.3+. See [runtime requirements](docs/INSTALL.md#requirements)
for library names. No compiler or administrator access is needed to unpack
and run the app.

Download **app.tar.gz**, **NOTICES.tar.gz** and **SHA256SUMS** from
[alpha.1](https://github.com/SweetAlpac4/alpaca-terminal/releases/tag/v0.1.0-alpha.1)
into an empty directory. Run these commands there as your desktop user.

```sh
set -eu
printf '%s  SHA256SUMS\n' b42213b156e79bc58cde351d1fa2b0023bc0cb31b206eea0f18a8c2e4a6c9bbf | sha256sum -c -
sha256sum -c SHA256SUMS
prefix="$HOME/.local/opt/alpaca-0.1.0-alpha.1"
mkdir -p "$HOME/.local/opt"
mkdir -m 700 "$prefix"
tar xzf app.tar.gz -C "$prefix" --strip-components=1 --no-same-owner
"$prefix/bin/alpaca-terminal" +version
"$prefix/bin/alpaca-terminal"
```

Stop on any error. Never overlay a system directory or an existing
prefix. For optional menu registration install desktop-file-utils.
Alpha.1 uses `python3 "$prefix/desktop.py" install "$prefix"`.

### Register a verified alpha.2 review package

If you have a review archive, follow the [verification and extraction steps](docs/INSTALL.md#verify-and-extract)
in a fresh directory. Set `prefix` to its absolute installation path.
Confirm the expected version, then register the menu and both commands.

```sh
"$prefix/bin/alpy" +version
"$prefix/alpaca-launcher" install "$prefix"
```

For recovery use `python3 "$prefix/desktop.py" install "$prefix"` instead.
The native helper runs once. It requires neither Rust nor Cargo. Python
remains a recovery option. These commands require the new files and
will not work with the alpha.1 download.

To upgrade, extract into a fresh path, verify the new app, then unregister
the old prefix and register the new one. Keep both until you have tested
the switch. Reverse the steps to roll back. To remove a registration,
use the same helper with `uninstall` and the registered prefix.
[Exact commands and interruption recovery](docs/INSTALL.md#upgrade-and-rollback)

## Settings and compatibility

Edit `${XDG_CONFIG_HOME:-$HOME/.config}/alpaca-terminal/config.ghostty`.
A legacy `config` in that directory is read first. Use
`alpaca-terminal +validate-config` to check changes. For a simple dark
profile, try these settings.

```ini
background = 191724
foreground = e0def4
cursor-color = ebbcba
font-size = 14
```

Copy only settings you understand. Avoid symlinking configuration
directories or overriding the application class with Ghostty's ID.
Put local themes in `alpaca-terminal/themes` under the same config root.
Shells still receive `TERM=xterm-ghostty` and Ghostty protocol metadata
for compatibility. Use `ALPACA_TERMINAL_VERSION` for the app version.

## Project Theseus

We change one component at a time and compare it with the pinned
upstream build. The VT engine, PTY, font stack, GTK frontend and OpenGL
renderer stay native. Rust is used for a standalone launcher helper and
an [offline VT checker](tools/vt-harness/README.md).

On an Intel N100, 12 alternating pairs at `38ec65998` measured
**12.68 ms** median warm registration with Rust and **80.87 ms**
with Python. This one-time setup change adds a 429 KB executable before
compression. These measurements cover launcher setup only.
[See the samples, ranges and separate local extraction trial](BENCHMARK.md#integrated-development-build-at-38ec65998).

The [cursor experiment](BENCHMARK.md#isolated-cursor-build) avoided
unnecessary renderer wakeups for steady and hidden cursors. Whole-process
CPU and memory savings remain unproven. Automatic Recall, scrollback
export changes, VT batching and texture reuse remain experimental and
are excluded from the release path.

## Limits and safety

- Alpha support is best effort. Keep a fallback terminal. Physical displays, input methods, long sessions and memory retained after closing panes need more testing.
- A slow destination can stall quitting during synchronous scrollback export. Resident input-tail latency blocks the experimental export changes.
- Shell history, clipboard managers and logs may keep sensitive text. Use synthetic data in reports. [Report vulnerabilities privately](SECURITY.md).

## Contribute

Start with the [contributor guide](CONTRIBUTING.md) and [code of conduct](CODE_OF_CONDUCT.md).
Native compilation requires **9 GiB available RAM and 6 GiB free disk**.
Use a provisioned builder for the [guarded build](docs/BUILD.md).
Small launcher tests run separately on the 8 GB target.

[Architecture](ARCHITECTURE.md) · [Roadmap](ROADMAP.md) · [Measurements](BENCHMARK.md) · [Changelog](CHANGELOG.md) · [Engineering log](docs/DEVLOG.md) · [Upstream sync](docs/UPSTREAM.md) · [Release gates](docs/RELEASING.md)

## Credits and license

Derived from Ghostty, copyright © 2024 Mitchell Hashimoto and Ghostty
contributors. See the [MIT license](LICENSE), [original README](README.ghostty.md),
[component licenses and source obligations](docs/NOTICES.md) and
[alpaca artwork provenance](images/alpaca/README.md). Third-party
components retain their own terms.
