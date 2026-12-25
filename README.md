<img src="images/alpaca/96.png" width="96" alt="Alpaca Terminal">

# Alpaca Terminal

Project Theseus is a native Linux terminal in the Alpaca Ecosystem, based on
[Ghostty v1.4.0](https://github.com/ghostty-org/ghostty/tree/83fb95624b0439ee660c2679b43b38c8b63769cd).
It keeps the Zig VT engine, PTY, GTK 4 frontend, font stack and OpenGL renderer.
Changes start with desktop identity and isolated packaging. Every later
replacement needs measured benefits and a rollback path.

**Evolve, don't regress.** Development happens on `develop`. Version `0.1.0-alpha.1`
is experimental. Check [GitHub Releases](https://github.com/SweetAlpac4/alpaca-terminal/releases)
for published builds and follow the [private install and rollback guide](docs/INSTALL.md).
The alpha archive omits the development SDK and third-party theme pack.
Bring your own themes. Keep Ghostty available as a fallback.
[Compatibility](COMPATIBILITY.md) and [performance](BENCHMARK.md) describe
what has actually been tested.

## Try a development build

Use an Ubuntu 26.04 x86-64 machine with GTK 4.18+, libadwaita 1.7+,
gtk4-layer-shell, EGL and a desktop OpenGL 4.3+ implementation. Keep the
whole tree in a private directory. Never merge its share or lib directories
into /usr, /usr/local or ~/.local. Those directories include upstream terminfo,
shell support and libraries with names also used by Ghostty.

Download the **app-linux-x86_64** archive from a successful
[Linux run on develop](https://github.com/SweetAlpac4/alpaca-terminal/actions?query=branch%3Adevelop)
for the commit being tested. Check the run and commit first. These are
short-lived CI artifacts. After extracting the outer artifact into an empty
directory, verify and extract the inner archive.

```sh
sha256sum -c SHA256SUMS
tar xzf app.tar.gz
./app/bin/alpaca-terminal +version
./app/bin/alpaca-terminal
```

The Linux icon set uses the owner-supplied Mayrell pixel artwork.
See the [icon source and contact sheet](images/alpaca/README.md).

The desktop ID is `io.github.SweetAlpac4.AlpacaTerminal`. For a local menu
entry, use desktop-file-utils, keep the private directory at a permanent
path without spaces and launch the installer from the source checkout.
It adds only a link and a per-user desktop entry.
No service needs to be enabled. Use the same prefix for removal.

```sh
python3 scripts/alpaca/desktop.py install /absolute/path/to/app
python3 scripts/alpaca/desktop.py uninstall /absolute/path/to/app
```

The standalone Rust helper is an optional alternative for x86-64 Linux.
See [build and recovery](tools/launcher-registration/README.md).

Shell completions in this prefix still target Ghostty. Leave them private.
The development pkg-config files also contain the original builder paths.
This is an application test tree. It is unsuitable for installing an SDK.

After uninstalling, remove the isolated app directory if no longer needed.
The user configuration remains in place.

## Alpaca Recall

Launch the private Recall build with `--gtk-single-instance=false` to open
its own window. In an integrated Zsh pane, right-click the terminal,
choose **Alpaca Recall…**, select **Enable Capture**, and
close the viewer. Run a non-interactive external command with the
`alpaca-recall` prefix.

```zsh
alpaca-recall /bin/sh -c 'printf "missing %s target\n" build >&2; exit 7'
```

After running other commands, open **Alpaca Recall…** and search for
`missing build target`. Select the matching command to see its start time,
working directory, exit code and combined output. Use **Copy Command** or
**Copy Output** to send the selected text to the desktop clipboard.

Capture starts off in every pane and applies only to explicit
`alpaca-recall` invocations. When capture is off, the wrapper exits
before starting the command. Pass an external executable and its
arguments. To use shell syntax inside a capture, run `/bin/sh -c`
as in the example. Run it in the foreground with stdout connected to
the terminal. Quoted command text is limited to 2 KiB.

Use Recall only for commands and output you are comfortable keeping in
memory while the pane is open. Recall keeps eligible text verbatim.
The wrapper passes EOF on stdin and runs without a controlling terminal.
Use regular terminal commands for interactive programs, password prompts,
terminal UIs and workflows that rely on job control.
Shell history and the system clipboard follow their own retention settings.

Recall retains the latest 32 completed executions per pane and up to
16 KiB of plain UTF-8 output for each. Oversized, control-sequence and
ambiguous output is marked unavailable. **Clear History** deletes the
entries for the pane and keeps capture enabled. **Disable and Clear**
turns capture off. Both controls discard pending results for that pane.
Press **Escape** to close the viewer. Closing the pane ends the session.
Recall has no history file, telemetry or synchronization. The first
preview supports directly integrated Zsh on Linux and clipboard export.

## Settings

Alpaca reads `${XDG_CONFIG_HOME:-$HOME/.config}/alpaca-terminal/config.ghostty`
after the legacy filename `config` there, if present. Themes go in `alpaca-terminal/themes`.
To reuse settings, copy only the desired keys into the new file. Review
relative includes, custom commands and class overrides. An explicit
`class = com.mitchellh.ghostty` defeats application isolation. Avoid symlinking
configuration directories. Use `alpaca-terminal +validate-config` to check
settings. The child still sees xterm-ghostty and Ghostty terminal protocol
metadata. ALPACA_TERMINAL_VERSION identifies the application.

## Build from Git

Build on a machine with enough memory. **Do not compile on the 8 GB target.**
A one-job build exhausted memory there. The guarded script requires at least
9 GiB available RAM and 6 GiB free disk. Use CI or another builder and test
the resulting binaries on the target. See [.github/workflows/linux.yml](.github/workflows/linux.yml)
for the exact ephemeral Ubuntu packages. X11 validation uses Xvfb, D-Bus,
ImageMagick, xclip, xdotool and desktop-file-utils. The source checkout requires
Zig 0.17.0 and Blueprint 0.20 or newer. The tool installer verifies hashes
and uses only the specified new directory.

```bash
git clone --branch develop https://github.com/SweetAlpac4/alpaca-terminal.git
cd alpaca-terminal
scripts/alpaca/tools.sh .alpaca-tools
export PATH="$PWD/.alpaca-tools/zig-x86_64-linux-0.17.0:$PWD/.alpaca-tools/blueprint/bin:$PATH"
scripts/alpaca/build.sh check
git worktree add --detach ../ghostty-reference 83fb95624b0439ee660c2679b43b38c8b63769cd
scripts/alpaca/build.sh baseline ../ghostty-reference
scripts/alpaca/x11.sh python3 scripts/alpaca/smoke.py zig-out/baseline/bin/ghostty
scripts/alpaca/build.sh app
scripts/alpaca/build.sh vt
app=zig-out/app/bin/alpaca-terminal
scripts/alpaca/x11.sh python3 scripts/alpaca/smoke.py "$app"
scripts/alpaca/x11.sh python3 scripts/alpaca/identity.py "$app" --upstream zig-out/baseline/bin/ghostty
scripts/alpaca/x11.sh python3 scripts/alpaca/input.py "$app"
```

## Developer tools

The [Rust VT harness](tools/vt-harness/README.md) checks the private
testing SDK. It has no role in launching or installing Alpaca Terminal.

## Maintenance

- [Architecture and actual C API](ARCHITECTURE.md) · [Roadmap](ROADMAP.md) · [Engineering log](docs/DEVLOG.md)
- [Contributing](CONTRIBUTING.md) · [Agent instructions](AGENTS.md) · [Security](SECURITY.md)
- [Changelog](CHANGELOG.md) · [Upstream sync](docs/UPSTREAM.md) · [Release process](docs/RELEASING.md)

Derived from Ghostty, copyright © 2024 Mitchell Hashimoto and Ghostty
contributors. See [MIT license](LICENSE), [original README](README.ghostty.md)
and [component notices](docs/NOTICES.md). Third-party components retain their
own terms.
