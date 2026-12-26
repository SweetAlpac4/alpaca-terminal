# Linux compatibility evidence

Apply the [milestone policy](docs/RELEASING.md). Alpha covers core operation,
coexistence and distribution. The extended matrix is beta work. A pass applies only to the action described. Tests
used Ubuntu 26.04.1 on the N100 and isolated CI builds. See
[BENCHMARK.md](BENCHMARK.md) for provenance and
[the raw reports](benchmarks/n100-20261221) for observed values.
Functional reports for the first build are in the root of the data directory.
The [follow-up reports](benchmarks/n100-20261221/final)
repeat Alpaca checks with the revised config guidance. LazyVim was tested
only against this follow-up and the reference. The paired tests used neither
the installed Ghostty nor the user's profiles. Temporary HOME and XDG directories protect real settings.

For newer coverage, see [Session 02](#session-02-on-intel-graphics) and
[the isolated cursor build](#day-3-session-2).
The tables below preserve the initial probes and their scope.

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

## Session 02 on Intel graphics

The [native reports](benchmarks/n100-20261221/native) extend the earlier
matrix. Both verified development builds ran on the N100 using a private
Sway display with GTK forced to Wayland or X11 via XWayland. The test
reads only that compositor's output. Sway reported Intel ADL-N, and
i915 render counters increased inside the terminal processes. Physical
scanout, GNOME behavior, DMA-BUF versus readback and standalone Xorg
remain open.

- A 50% black background over white produced a center sample of #7f7f7f.
  A Kitty 24×24 RGB image at 12×6 cells rendered red, then green after
  reusing ID 7. A two-frame animation showed red, green, red. Deletion
  left zero spans of either color. Each solid frame contained 1,890
  eight-pixel spans on Wayland or 1,815 on XWayland. No screenshots saved.
- See [surface measurements](BENCHMARK.md#intel-surface-recovery) for
  repeated tab and split tests. Early Ghostty harness trials missed
  close commands on Wayland and tab or close commands on XWayland.
  The recorded runs use timed wtype input on Wayland and focused xdotool
  input on XWayland. Pane close uses a test binding. Rapid input remains
  open. These tests cover split-driven PTY resizing, excluding window drags.
  The XWayland log also showed `failed to get pin for clicked point` in
  Surface.linkAtPos twice on Ghostty and six times on Alpaca. Recheck
  pointer focus and link hit testing during pane changes. No mouse
  selection result follows from these keyboard-driven cycles.
- In a temporary home, [registration.py](benchmarks/registration.py)
  installed, refused duplicate and wrong-prefix operations, verified
  absolute launcher commands and config through the link, and removed the
  registration for each prefix in order. Run
  `python3 -B benchmarks/registration.py PREVIOUS_APP CURRENT_APP` with
  extracted app roots. Here the order was f84c064d0 → 961804a1e →
  f84c064d0. Both have identical application binaries. This verifies
  switching paths and preserving settings, leaving version migration open.
- All direct runtime entries resolved on this host without the build
  sysroot. `readelf -d` lists FreeType, HarfBuzz, Fontconfig, EGL,
  gtk4-layer-shell, Wayland client, libadwaita, GTK 4, GIO, GObject, GLib,
  X11, libm, libc and the x86-64 loader. Check a clean target too.
  [Notice and payload review](docs/NOTICES.md) remains incomplete.

### Additional Wayland workflows

[workflows.py](benchmarks/workflows.py) starts interactive Zsh with a
temporary Powerlevel10k profile. Both builds produced the same
[results](benchmarks/n100-20261221/native/workflows.jsonl).

- The basic probe checked p10k and the injected prompt hook, staged a
  Unicode file, found its text in the Git diff and ran Fastfetch terminal,
  shell and OS modules without a logo. A private tmux server displayed
  the test text and retained the same pane PID across detach and reattach.
- The direct Yazi payload entered the only subdirectory with l and wrote
  the expected path on q. Ramtop is a GTK application launched from the
  shell. It appeared in Sway's window tree, received F5 and Escape and
  exited successfully. No process was selected or stopped. The probe
  does not assert refreshed values.
- Sonora's isolated desktop panel changed pixels across Tab and quit on
  q. This alone cannot distinguish a view switch from another redraw.
  No media account was connected. The earlier Pinfetch and LazyVim core
  evidence still applies only to the described builds and actions.
- The stock Codex TUI ran inside a recording PTY with an empty CODEX_HOME.
  The temporary transcript contained onboarding text, grew after Down
  and the CLI exited with status zero following Ctrl+C. No login, prompt
  submission or wrapper test. Only the result was retained. Both terminal
  logs again showed mode 7727, without a confirmed source or impact.

Use absolute paths to trusted programs and the directory containing
sonora*.py. Keep the environment isolated and use a fresh compositor.
The probe also needs util-linux script, tmux, Zsh, Git and Fastfetch.

```bash
benchmarks/headless.sh wayland python3 -B benchmarks/workflows.py "$base" "$app" \
  --p10k "$P10K_THEME" --yazi "$YAZI_BIN" --ramtop "$RAMTOP_BIN" \
  --panel "$SONORA_PANEL" --sonora "$SONORA_MODULE_DIR" --codex "$CODEX_BIN"
```

## Day 3 session 2

The isolated cursor build at `9515f5c204bc08b719e96b064037dc8379ab8239`
passed 39 focused engine tests and five matching SDK tests. A private
bus confirmed two independent terminal owners and configuration
isolation with pinned Ghostty. The Xvfb input suite passed keyboard,
mouse, selection and clipboard round trips.

| Area | Verified behavior |
|---|---|
| Native Wayland and XWayland | Both cursor phases restored after hide/show and workspace switching. The alternate screen showed a blinking underline, the inactive tab hid its cursor, and split focus routed key events to the expected PTY. Closing the tab, split and final surface reaped their children. |
| GTK preedit | XWayland Unicode entry displayed preedit, committed λ and resumed both blink phases with the cursor mode held constant through commit. Wayland Compose displayed preedit and committed é. The Wayland fixture can leave a steady outline after commit on the baseline, which bounds its immediate rearm coverage. |
| Kitty graphics | Native pixel checks passed on both backends for transparency, replacement, red/green animation and deletion. Pinfetch preview produced 1,610 matching red and green spans on Xvfb. |
| Unicode, Nerd Font, emoji and ligatures | Glyph rasters matched pinned Ghostty on Xvfb. The selection check copied all 160 lines. |
| Zsh, Powerlevel10k, tmux, Neovim and Fastfetch | Isolated prompt hooks, terminfo, tmux child and Fastfetch modules passed. LazyVim 15.15.0 displayed the UI, Unicode fixture and true colour with its minimal profile. |
| Yazi, Sonora and Codex CLI | With isolated profiles on Wayland, Yazi navigated and returned the expected directory, Sonora redrew and quit, and Codex onboarding responded to input and exited. Live Spotify, authenticated Codex and personal plugins remain outside the fixture. |

The [raw evidence](benchmarks/n100-20261223-session2) contains the run
results. The M2 export branch has its own
[compatibility and promotion report](https://github.com/SweetAlpac4/alpaca-terminal/blob/1127515da/docs/M2-PROMOTION.md).

## Manual acceptance checklist

Use a disposable desktop login and both verified private trees with matched
settings. Record build hashes, session, scale, versions and outcomes for
each run. Use synthetic content for selection and clipboard tests.

1. In GNOME Wayland, XWayland and a separate Xorg login, launch both
   terminals from the menu. Confirm distinct icons, activation, shortcuts,
   notifications, directory opening, config reload and clean removal.
2. Resize and move windows between scales. Inspect opacity over text,
   ligatures, emoji and animated Kitty images through scroll, resize and
   delete. Check focus, IME, drag selection, paste and clipboard denial.
3. Use trusted copies of the daily profiles. Exercise P10k startup and
   exit status, tmux reattach and image passthrough, full LazyVim edit,
   completion and LSP, Yazi previews, Pinfetch panels, Fastfetch logo,
   Sonora playback and artwork, Ramtop refresh, authenticated Codex input
   and Git diff paging. Compare output and key handling with Ghostty.
4. Repeat rapid tabs, splits and window closes with running and suspended
   test jobs. Verify descendants exit. During a multi-hour session check
   history after reflow, latency under output, suspend/resume and recovery.
   Follow the [paired measurement plan](BENCHMARK.md#remaining-gates) for
   cold boots, timings and memory. Reserve pressure tests for a dedicated
   host. Track outstanding noncritical checks through beta.


## Owner report before alpha

On the physical desktop the owner reports successful launch alongside a
working Ghostty installation. Copying the complete configuration, themes
and assets restored visual parity. Powerlevel10k, tmux, Pinfetch, Sonora,
graphics, animations and the dashboard appeared functional. The owner
reported no obvious issues in other manual use. ALPACA_TERMINAL_VERSION
showed 0.1.0-dev and TERM and TERM_PROGRAM reflected tmux. This is informal
development-build evidence. Individual matrix rows remain scoped to the
tests recorded above.

The longer XWayland harness signaled failure after all application exit
records, during a session when the wrapper itself was edited. The shorter
fixed-wrapper rerun returned zero. No application failure or lost PTY was
observed in the completed records. The cause remains unresolved. Treat it
as a noncritical test limitation and repeat the longer batch for beta.

## Alpha runtime checks

The private runtime at b7c6862cc reported 0.1.0-alpha.1 and Ghostty
1.4.0. Dynamic dependencies resolved on the N100. Xvfb probes confirmed
two independent bus owners, config isolation, key, mouse, clipboard,
420 cyan and 882 red and green spans, alternate restoration and injected
Zsh hooks. The private launcher switched from the development prefix
to the alpha and back, refused collisions and retained settings.
Private Wayland and XWayland each passed a single Intel Kitty animation,
replacement, delete and tab/split cycle with three child hangups.
The final package contained the same runtime files. No new performance
campaign or blanket physical desktop sign-off. See [published files](docs/DEVLOG.md#2026-12-21--session-03--alpha-published).

## Developer VT checks after alpha

The [Rust fixture](tools/vt-harness/README.md) and Python ctypes probe
agreed on the reference and candidate libraries. The zero-based cursor
was [43,0] on primary, [4,3] on alternate, [43,0] after restore and
[11,1] at 32×24. Replies were ESC[1;44R, ESC[4;5R and ESC[2;12R.
Neither set the processing-error flag. The allocation denial fixture,
invalid sizes, malformed UTF-8, embedded NUL, callback limit, independent
handles, repeated teardown, changed header and stdin limit were exercised.
No leak was reported in local LeakSanitizer runs of the five Rust tests
on both libraries. Coverage excludes allocator paths outside those tests,
full cell and attribute comparisons and the terminal process itself.

## Owner report on the published alpha

The owner uses 0.1.0-alpha.1 as a daily driver and reports that it feels
the same as Ghostty, with no issues that interfere with daily work.
This is manual user feedback. The unchecked compatibility rows remain open.

## Transactional launcher pilot

The updated Python and native Rust helpers installed and removed each
other's entries and the original alpha layout in temporary homes. They
passed 80 injected SIGKILL and EIO cases, concurrent install tests, missing
icon and validator checks, read-only directories, stale and modified file
refusals and symlink conflicts. [Real desktop ID launches](benchmarks/n100-20261222)
through GTK passed on private Wayland and Xvfb. Both opened the verified
alpha executable under the Alpaca bus name, used its resource prefix,
and exited with their test PTY. Physical menu appearance and display
integration in a dedicated login remain on the manual checklist.

The follow-up Intel run used both verified binaries with the existing
private compositor harness. Two AB/BA pairs per backend exercised Kitty
pixels, replacement, animation and deletion, and one tab/split cycle
per launch. Each solid frame produced 1,890 matching spans per color on
Wayland and 1,815 on XWayland. All 24 recorded PTY children were gone at
recheck and both wrappers returned zero. These short trials supplement
the earlier alpha evidence. Physical display and long-session coverage
remain open. [Raw reports](benchmarks/n100-20261222).

## Packaged registration rehearsal on 2026-12-26

The [raw evidence](benchmarks/n100-20261226-launcher) uses packaging
`24484467c` with the previously verified `9515f5c20` app. These checks are
limited to Ubuntu 26.04.1 x86-64 on Intel N100. They do not qualify a new
release revision.

| Surface | Observation | Remaining coverage |
|---|---|---|
| Staged files | Two identical archive pairs. Fresh extraction, inner hashes, notice equality, launcher with validator-only PATH and both cross-removals passed. Wrong digest and revision rejected. | Exact candidate provenance and distribution review |
| Installer | Both paths passed clean install, upgrade, rollback, uninstall, edited target and foreign file refusal, missing dependencies, symlinks, read-only and competing installs. All 80 injected failures recovered. Verified alpha.1 interoperability. | Power loss, hostile concurrent editors and network filesystems |
| Xvfb | Separate D-Bus owners and configuration, PTY exit, 882 red and 882 green Kitty spans, keyboard, mouse, selection copy/paste, matching glyph and ligature rasters, Zsh, Powerlevel10k, terminfo, tmux child, Neovim and Fastfetch passed. | Physical input, layout and font variety |
| Private Intel Wayland and XWayland | Both helpers opened the registered app and reaped the child. The separate opacity runs on the same executable matched 7f7f7f and passed Kitty replacement, animation and deletion. All 24 recorded children were absent afterwards. | Physical desktop session and menu appearance |
| Tab and split focus | XWayland completed. Wayland timed out on the second candidate's restored tab input once. The full unchanged retry passed. | Investigate intermittent key delivery before drawing a regression conclusion |

### ALpy two-command layout

[Local fault counts](benchmarks/n100-20261226-launcher/faults-alpy.jsonl)
and [launcher CI](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/51940842666)
at `5bfa3aebb` cover both templates. In temporary homes the helpers
recovered 80 single-link and 96 two-link injected failures. A changed or
unrelated `alpy` target blocks the new installation. Removing the earlier
registration preserves an unrelated `alpy` command. These fixtures are
distinct from application, icon and archive verification.

### Extracted ALpy preview

The [Linux workflow](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/51940842669)
on head `5bfa3aebb` built merge revision `1d6d7fd39`. Both trees have
the same Git tree ID. The Ubuntu builder reported 14,886 MiB available
before the native build. The VT and C suite passed 3,715 tests, skipped
37 and failed none. GTK smoke, identity, input, Rust VT checks, icons
and the separate package job passed. The optional SDK-only job did
not run. These checks cover the development tree, which retains the
alpha.1 version string.

Two stages from the authenticated [inputs](benchmarks/n100-20261226-launcher/alpy/inputs.json)
matched on the N100. Verified both manifests, the installed and embedded
18-icon sets, all six embedded font faces against the published alpha,
hidden shell files and notice copies. The extracted app resolved its
libraries on Ubuntu 26.04.1. The combined binary predates the expanded
glyph notices and the updated install guide. Do not distribute that
staging archive. The Linux workflow's packaging job and local packaging
used separate builder environments and produced different checksums.

| N100 isolated test | Result |
|---|---|
| Registration | Both helpers installed, replaced, rolled back to alpha.1 and removed registrations. Verified the package with a validator-only PATH and cross-removal. The [176 injected failures](benchmarks/n100-20261226-launcher/alpy/faults.jsonl) recovered. |
| Private Xvfb | Both commands returned the same version. The pinned upstream and the new app held separate D-Bus names and settings. The original config remained intact. Kitty rendered 882 red and 882 green spans. Mouse, keyboard, selection, clipboard, glyph and ligature checks passed. |
| Shell applications | Zsh hooks, Powerlevel10k, terminfo, Git, tmux child exit, Neovim and Fastfetch passed in a disposable profile. |
| Menu on Intel Wayland and XWayland | Both Python and Rust activated the correct desktop owner and resources in a private Sway session. The child and terminal exited on both backends. |

### Integrated build on 2026-12-26

The [full Linux job](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/51944232583)
and [launcher job](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/51944232576)
passed at `38ec65998fbd5d30030211f4c7746c820e8c8af5`. The VT and C
suite reported 3,715 passed, 37 skipped and zero failures. Five Rust
tests passed. Verified the [downloaded inputs](benchmarks/n100-20261226-launcher/develop/inputs.json)
against the Actions artifact ID, digest, source markers and checksums.
Repeated staging on the N100. The packaged app and helper bytes matched
the preview above. The expanded glyph licenses, install guide, hidden
shell sources and both notice copies matched the intended files. The six
recognized embedded font spans matched the original alpha.1. Tested
menu and command ownership, alpha.1 switching, rollback, fallback and
[176 injected recoveries](benchmarks/n100-20261226-launcher/develop/faults.jsonl).
The checker also rejected a changed digest, altered alias, hard link,
duplicate member, setuid file and parent traversal before extraction.

The [isolated Xvfb probes](benchmarks/n100-20261226-launcher/develop/xvfb.jsonl)
passed for independent owners, config, PTY, keyboard, mouse, clipboard,
Kitty, Unicode, ligatures, Zsh, Powerlevel10k and tmux. The [menu launches](benchmarks/n100-20261226-launcher/develop/menu.jsonl)
passed with both helpers on Xvfb, Wayland and XWayland.

Two trials per binary and backend ran on private Intel Sway sessions.
Both ALpy and the pinned Ghostty rendered 7f7f7f for the opacity probe,
replaced, animated and deleted Kitty images, and reaped all 24 tracked
PTY children across both backends. Separate cursor, tab, split and input
probes completed on both backends. Process IDs were converted to counts
and machine-specific timestamps were removed from the graphics records.

| Private backend | Pixel and lifecycle probes | Focus probes |
|---|---|---|
| Wayland | [Results](benchmarks/n100-20261226-launcher/develop/native-wayland.jsonl) | [Results](benchmarks/n100-20261226-launcher/develop/focus-wayland.jsonl) |
| XWayland | [Results](benchmarks/n100-20261226-launcher/develop/native-x11.jsonl) | [Results](benchmarks/n100-20261226-launcher/develop/focus-x11.jsonl) |

Physical display sessions and other GPUs remain untested here. This
integration still has the old version string. Historical artwork rights
and full glyph attribution remain open. These are development results.

### Alpha.2 review scope

The results at `38ec65998` precede the version change. Require fresh
Linux and launcher runs at the release branch SHA. Check the installed
version through both names, the original desktop ID, all 36 icon paths,
the source and notice inventories and the isolated runtime matrix.
Record any failures and retries separately. Physical desktop coverage
and historical redistribution review remain open.
