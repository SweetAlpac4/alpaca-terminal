# Linux compatibility evidence

The gate is **open**. A pass applies only to the action described. Tests
used Ubuntu 26.04.1 on the N100 and isolated CI builds. See
[BENCHMARK.md](BENCHMARK.md) for provenance and
[the raw reports](benchmarks/n100-20261221) for observed values.
Functional reports for the first build are in the root of the data directory.
The [follow-up reports](benchmarks/n100-20261221/final)
repeat Alpaca checks with the revised config guidance. LazyVim was tested
only against this follow-up and the reference. The paired tests used neither
the installed Ghostty nor the user's profiles. Temporary HOME and XDG directories protect real settings.

## Desktop and terminal

| Feature | Evidence | Remaining scope |
|---|---|---|
| Public VT C library | The pinned Linux headers matched. Direct calls against each shared library returned identical cursor positions, resize state and PTY replies. | All other API groups, schema checks and ABI stability across releases. |
| Desktop identity and coexistence | Passed. Desktop file validated. Ghostty and Alpaca owned different D-Bus names with two live PIDs on one private bus. Both children selected their own resources even with a stale inherited path supplied to Alpaca. | Real session activation, file manager plugins, notifications, global shortcuts, debug and sandbox packaging. |
| User registration | Installed the private launcher in a temporary home, rejected a duplicate and removed the original registration. | No system or user menu changes made. Check live menu icon and launch in a test account. |
| Config, font and transparency | Ghostty sentinel stayed at 17 pt. Alpaca loaded a legacy 14 pt setting then 15 pt from config.ghostty. The fixture also supplied background-opacity 0.9. First-run help, config validation and config display exited successfully and only the Alpaca config was created. The font raster probe selected 14 pt. | Visual opacity under a compositor, conditional themes, live reload and custom class overrides. |
| Wayland | Both clients opened briefly on GNOME with GDK forced to Wayland and DISPLAY removed. Mesa reported OpenGL 4.6. The PTY returned the expected cursor position and exited cleanly. | No Wayland capture or input injection. Check actual pixels, GPU path, scaling, focus, IME and windows. |
| X11 | Isolated Xvfb with Mesa OpenGL 4.5, 24-bit colour and a private session bus ran the checks below. | A full X11 desktop and XWayland with the actual compositor remain unverified. |
| ANSI, true colour, alternate screen | Both produced 420 cyan eight-pixel spans, switched to alternate content, then restored the primary spans and cursor. | Broader colour spaces, complex state transitions and compositor colour management. |
| Kitty graphics | An acknowledged raw 24×24 RGB image produced 882 red and 882 green spans on the alternate screen in each build. The burst test separately checked final visible colours after 256 transmissions. | See Pinfetch for PNG output. Animation, image ID reuse, deletion, scroll anchors and GPU presentation need coverage. |
| Kitty keyboard and mouse | Mode push, query and pop worked. A real X11 key event encoded as CSI 97u. A click produced SGR press and release at cell 15,7. | Modifiers, key release, IME, pixel reporting and drag modes. |
| Selection and clipboard | A test select-all binding, copy, xclip readback and paste round trip passed on the private display. An independent copy matched all 160 scrollback lines. | Primary selection, mouse drag, OSC 52 permissions and clipboard integration on Wayland. |
| Unicode, emoji, Nerd Fonts and ligatures | Combining acute, CJK and emoji advanced five cells in total. With the repository's JetBrainsMono Nerd Font exposed only to each temporary home, hashes matched upstream for the icon row, colour emoji and programming operators. Disabling calt, liga and dlig changed the operator raster in both builds. | More scripts, fallback mixes, DPI changes, wide clusters on wrap boundaries and per-glyph correctness. |
| Tabs, split panes, resize and reflow | Two tabs and a right split created three distinct PTYs. A 113-character line was written once. Resize checks used cursor reports at 99, 49 and 99 columns. Closing a pane restored the previous size and closing the tab preserved the first PTY. | Multi-window moves, stacked splits, saved state, reflow of images and long wide-glyph history. |
| Child cleanup | All three test children recorded SIGHUP, exited and disappeared. Natural child exit also closed the terminal. | Descendants, suspended jobs, rapid close, confirmation and long-lived memory retention. |

## Shell and applications

| Item | Observed on both builds | Remaining scope |
|---|---|---|
| Zsh, Powerlevel10k and shell integration | Interactive Zsh, prompt functions, injected hooks, private resource paths, terminfo lookup and command entry succeeded. Used a minimal temporary .zshrc and the installed theme. | Instant prompt, directory tracking, SSH, exit status and users' plugins. |
| Tmux | A clean server ran its inner PTY command and exited successfully. | Reattach, passthrough, nested keyboard and graphics modes. |
| Neovim and LazyVim | Neovim 0.11.6 ran without config and redrew Unicode. A separate profile loaded LazyVim 15.15.0 core, lazy.nvim and snacks.nvim. The UI, VeryLazy hook, true colour and Unicode buffer checks passed. | Full LazyVim plugin set, user configuration, completion, LSP and keymaps. |
| Yazi | Direct Snap payload stayed active for two seconds and exited with q in a scratch directory. | Snap launcher integration, previews, navigation and actions. |
| Fastfetch | Terminal and shell modules exited successfully with logo disabled. | Graphics logos and other modules. |
| Pinfetch | Help and preview passed. A 240×120 red/green PNG sent through the installed kitten helper produced 1,610 eight-pixel spans per colour on each terminal. | Persistent tmux panel, custom boxes and animated images. |
| Sonora TUI | spotify-panel --desktop with isolated Sonora modules stayed active and quit with q. | Live media, artwork, playback and other modes. |
| Ramtop | Unverified. The local Ramtop source identified a GTK application. | Identify a terminal workload and test it separately. |
| Codex CLI | The stock binary returned success for --version. | Interactive UI, wrapper, authentication, rendering and input. |
| Git applications | Git status succeeded in a temporary repository. The tig status UI opened on a staged file and exited on q. | Interactive diffs, pagers and other clients. |

Both application runs logged `unimplemented mode: 7727`. The source of that
mode and any visible impact remain unresolved. A zero exit status alone
cannot establish full interactive compatibility.

## Reproduction

Use a trusted checkout and the build prerequisites in [README.md](README.md).
The X11 wrapper creates an isolated display. The tests reject an unrelated
desktop before capturing pixels or sending input. The Wayland script
briefly opens a native window and performs no capture. Supply local paths
only for trusted, installed optional programs. Missing programs can be
skipped by the shell probe. Check the individual result keys.

```bash
base=zig-out/baseline/bin/ghostty
app=zig-out/app/bin/alpaca-terminal
x=scripts/alpaca/x11.sh
python3 -B benchmarks/vt.py zig-out/baseline
python3 -B benchmarks/vt.py zig-out/app
for bin in "$base" "$app"; do
  "$x" python3 -B scripts/alpaca/smoke.py "$bin"
  "$x" python3 -B scripts/alpaca/input.py "$bin"
  "$x" python3 -B scripts/alpaca/apps.py "$bin" --p10k "$P10K_THEME" --codex "$CODEX_BIN"
  "$x" python3 -B scripts/alpaca/tui.py "$bin" --yazi "$YAZI_BIN" \
    --panel "$SONORA_PANEL" --sonora "$SONORA_MODULE_DIR"
  "$x" python3 -B benchmarks/panels.py "$bin"
  "$x" python3 -B benchmarks/lazyvim.py "$bin" "$HOME/.local/share/nvim/lazy"
  python3 -B scripts/alpaca/wayland.py "$bin"
done
"$x" python3 -B scripts/alpaca/identity.py "$app" --upstream "$base"
"$x" python3 -B benchmarks/glyphs.py "$base" "$app"
```

The LazyVim probe copies Lua code from the three named plugins into an
empty profile. It disables installation, package discovery and update checks.
The panels test requires tig, Pinfetch, kitten and ImageMagick 7.
For the raster comparison use a host with Noto Color Emoji. The test exposes
the checked-in Nerd Font via private Fontconfig search directories. The
[benchmark procedure](BENCHMARK.md) includes the tab and split checks.
No feature in the remaining-scope column has been signed off.

## Hosted Linux verification

[Run 50811001340](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/50811001340)
passed on develop at `961804a1ebcb40aac03d2854fba8afc3151c9a4c`.
The upstream debug VT and C test executable reported **3,715 passed,
37 skipped and 0 failed**. The suite has upstream skips and does not
cover every GTK interaction. Formatting, lint, compilation, rendered
pixels, desktop identity, config and input passed. Rust checks remain
conditional. The separate pristine reference run is linked in BENCHMARK.md.

The [verified archive checksums](benchmarks/n100-20261221/final/ci-SHA256SUMS)
apply only to this CI run. The extracted executable and resources matched
the follow-up benchmark build byte for byte. The static and shared VT
library files differed. The app does not dynamically load libghostty-vt
as a link dependency. The new shared library exported the same 211 names
and passed the [same direct C probe](benchmarks/n100-20261221/final/vt-ci.json).
We repeated the rendered-pixel and two-process coexistence probes on
the downloaded app. No claim of bit-reproducible SDK archives is made.
