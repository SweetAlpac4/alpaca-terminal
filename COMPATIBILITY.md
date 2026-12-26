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

For newer coverage, see the [Session 02 results](#session-02-on-intel-graphics).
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

## Offline M2 scrollback checks

On both verified C VT libraries, the streamed and allocated bytes agreed
for fixture history in plain text, VT and HTML. The fixture checks combining
marks, CJK, emoji, truecolor and bold attributes, HTML escaping, preserved
or joined soft wraps, resize/reflow, and empty alternate-screen history
with primary restoration. A complete compression pass preserved the same
fixture bytes. A separate synthetic C fixture received OSC 133 phases with
and without optional command and status fields, and read the latest OSC 7
directory. These tests exercise the offline checker. Live scrollback
export timing, history access during concurrent output and command metadata
association with retained rows remain open.

The physical-page probe also found a plain-text boundary mismatch even
when a separator was inserted between individually formatted SDK pages.
The released alpha's idle VT export produced identical hashes with
compression enabled and disabled on the synthetic history. The real
action also produced a temporary file and returned its path while the
PTY was active, with the captured prefix varying by scheduling.
Resize and trimming were checked before taking fresh SDK selections.
Concurrent resize, writer failure and cancellation of a new GTK path
still need an application candidate. [Production reference](BENCHMARK.md#m2-production-zig-export-reference)

The offline Zig preserved-page traversal passed explicit hard and soft
physical-page joins in plain, VT and HTML, including a compressed wide
spacer endpoint. Refusing a decode allocation left the source page
compressed. The long VT fixture matched the verified develop GTK
export byte for byte when both used the same foreground and background.
Live candidate input, concurrent reflow and cancellation remain open.
[Preserved-page results](BENCHMARK.md#preserved-zig-pages)

## GTK preserved-page export

The `038b0421b` test build matched the verified develop export in
isolated Xvfb for plain, VT and HTML fixtures. This covered hard and
soft wraps, Unicode and styles, full screen, selection and scrollback,
repeated exports, pruning, resize and concurrent PTY cell overwrite.
The alternate screen produced no history file. Refusing decode storage
and limiting the file writer each left no partial output and preserved
PTY input. The same compressed-history fixture also matched in two
private Intel Wayland export pairs.

The candidate and pinned Ghostty matched Kitty replacement, animation
and deletion pixels on private Intel Wayland and XWayland. Tab and split
reflow passed and all 24 fixture child processes were gone afterwards.
The local Xvfb smoke, identity and input checks passed. These checks use
virtual displays and the paste-path delivery action.
[Native reports](benchmarks/n100-20261222/m2-native-reused)

### M2 VT batching candidate

At `c0f15be0f`, a new test compares VT bytes and trailing state with
the coordinate-tracking path, including a run longer than the 512-byte
buffer, style changes, gaps, combining marks, CJK, emoji and erased
backgrounds. All 126 formatter cases passed in the expanded filtered
VT run. The initial focused run overlaps this set.

Private Xvfb smoke saw 882 red and 882 green Kitty spans with 420 cyan
spans before and after alternate-screen use. The desktop ID and
isolated configuration, mouse, key and selection round trip passed.
[Build and test records](benchmarks/epyc-20261224/m2-vt-runs/build.json)

In [private Xvfb trials](benchmarks/epyc-20261224/m2-vt-runs) repeated
screen exports, a resized and pruned selection and compressed history
during active PTY overwrite matched the reference. Both 4 KiB file
limit trials reported write failure, removed the partial output and
delivered the following key. The change affects VT runs only. Earlier
plain and HTML checks and FUSE fault results apply to their original
revisions.

The private Intel [Wayland and XWayland trials](benchmarks/n100-20261224/m2-vt-runs)
used the pinned Ghostty and candidate in AB/BA order. Both binaries
matched opacity, replacement, animation and deletion. Each solid frame
had 1,890 color spans on Wayland and 1,815 on XWayland. Tab and split
geometry recovered and all 24 test PTYs reported hangup and exited.
All 18 icons matched source, embedded and installed files inside the
private prefix. Two earlier XWayland starts stopped on the reference
before candidate launch. The first saw a white frame at the opacity
check. The second hit the 2 GiB runtime guard. The complete run waited
for more headroom and used the same pixel and memory thresholds.
