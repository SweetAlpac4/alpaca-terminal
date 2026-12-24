# Alpaca Terminal architecture

## Phase 0 source audit

This audit covers the Linux desktop path in [Ghostty v1.4.0](https://github.com/ghostty-org/ghostty/tree/83fb95624b0439ee660c2679b43b38c8b63769cd)
at `83fb95624b0439ee660c2679b43b38c8b63769cd`. Paths and defaults below
refer to that commit. Runtime observations belong in [COMPATIBILITY.md](COMPATIBILITY.md)
and [BENCHMARK.md](BENCHMARK.md).

**Keep the GTK executable as the Phase 1 foundation.** It uses the terminal
engine directly through Zig modules. The public C library exposes useful
terminal state, but replacing GTK with a C ABI consumer would also require
providing process management, presentation, fonts, user interaction and
policy. A change of language alone does not justify that work.

## One window, one tab, one pane

`src/main.zig` selects the entry point. `src/main_ghostty.zig` initializes
global state, handles CLI actions and starts the core `App` and its runtime.
`src/apprt.zig` selects concrete application and surface types at compile
time. The Linux default is GTK. The interfaces in `src/apprt/action.zig` and
`src/apprt/surface.zig` are useful places to trace operations, but their
Zig types and callbacks are internal.

| Owner | Responsibilities and code |
| --- | --- |
| Process | `src/App.zig` tracks live surfaces, focus, the action mailbox, configuration propagation and the shared font grid set. `src/apprt/gtk/App.zig` bridges the core and the GTK application, whose `run` method drives the GLib main context. |
| Desktop | In `src/apprt/gtk/class/`, `application.zig` loads configuration and handles activation, actions and windows. `window.zig` holds an Adwaita tab view. `tab.zig` owns a split tree. |
| Pane layout | `class/split_tree.zig` implements splitting, resizing, moving, zoom, navigation and close confirmation. Its model specializes `src/datastruct/split_tree.zig` for GTK surface objects. Rebuilding the layout must preserve surviving surfaces and their processes. |
| Terminal session | `class/surface.zig` handles GTK events and widget lifetime. `src/apprt/gtk/Surface.zig` adapts runtime calls. The core `src/Surface.zig` owns rendering, I/O, input state, selection gestures and optional search work. Each split leaf carries these costs, even when tabs share a font grid. |

### PTY, child and event flow

1. `Surface.init` obtains a font grid, calculates geometry, initializes
   `termio.Termio` and the renderer, then starts renderer and I/O threads.
   `src/termio/Exec.zig` owns the normal subprocess backend.
   `src/pty.zig` opens a PTY pair and configures termios. The fork/exec path
   in `src/Command.zig` and `Exec.Subprocess.start` connects the slave to
   standard streams and uses `setsid` and `TIOCSCTTY` during child setup.
   The parent closes its slave copy and keeps the master.
2. On POSIX the gather thread drains the nonblocking master into rotating
   buffers. The reader feeds batches to `Termio.processOutput` under the
   renderer-state mutex and calls `yieldToDemand` at batch boundaries so a
   waiting renderer can acquire the lock. The libxev I/O loop handles writes,
   process monitoring, coalesced resizes and timers. See `Exec.ReadThread`,
   `src/termio/Thread.zig`, `Termio.zig` and `src/renderer/State.zig`.
   Replacing a pane with a simple blocking read loop would change backpressure
   and interactive latency. Measure the thread and descriptor cost per pane.
3. `src/terminal/stream.zig` combines UTF-8 decoding, a SIMD path, the
   `Parser.zig` state machine and typed actions. The application uses
   `src/termio/stream_handler.zig` to update the terminal, send replies to
   the PTY, wake the renderer and post effects such as titles to the surface.
   `src/terminal/Terminal.zig` holds modes, colours and cursor operations.
   `sgr.zig`, `color.zig` and `style.zig` carry rendition and RGB attributes.
4. Resizes travel from widget allocation and scale through grid metrics
   to `Termio.resize`, which changes the PTY size with `TIOCSWINSZ` and
   resizes the terminal under the same lock. This keeps an immediate redraw
   triggered by SIGWINCH from being parsed at the old dimensions.
5. Child exit posts a surface message. Closing a live surface also goes
   through quit policy. `Surface.deinit` stops search, joins renderer and
   I/O workers and then frees shared state. On I/O shutdown, `Exec.threadExit`
   stops the subprocess and wakes and joins the reader. The normal POSIX
   path in `Subprocess.killCommand` uses process-group SIGHUP and checks
   child exit. Test natural exit, rapid close, active jobs and descendants
   separately. A window disappearing does not establish that children exited.

### Screen state and memory

`src/terminal/ScreenSet.zig` initializes the primary screen and can create
the alternate screen lazily. Each `Screen.zig` has a `PageList.zig` of
`page.zig` storage with cells, styles, graphemes and links. Tracked positions
pin logical content through scrolling and reflow. In `Terminal.resize`,
primary reflow follows wraparound mode. The alternate screen has no history
and resizes without reflow. Exercise wide glyphs, selection, saved cursor,
search and image anchors across width changes and history trimming.

The application sets these values through `src/config/Config.zig` and
`src/termio/Termio.zig`. Embedders must choose their own options.

| Setting | Upstream application default | Interpretation |
| --- | --- | --- |
| `scrollback-limit-bytes` | 50,000,000 | Per surface, allocated lazily. Counts uncompressed pages including active rows. The visible screen is always accommodated. |
| `scrollback-limit-lines` | Unlimited | Counts physical history rows, including soft wraps. Trimming is page-granular and the first applicable limit wins. |
| `scrollback-compression` | Enabled | On supported builds `src/renderer/Thread.zig` schedules bounded steps after 250 ms of relevant inactivity and avoids blocking for the terminal lock. |
| `image-storage-limit` | 320,000,000 bytes | Separate image budgets for primary and alternate screens. Neither a preallocation nor a cap on GPU texture memory. |

On 64-bit Linux, `src/terminal/mem.zig` can release physical backing while
preserving virtual addresses. Accessing cold history can restore pages.
Sample immediately after output, after idle and after scrolling back.
Use process PSS and private pages alongside RSS. Report exported GPU buffers
separately and avoid adding their nominal sizes to private memory.

## Rendering and presentation

`src/renderer/Thread.zig` uses wakeups for normal work and timers for cursor
blink, shader effects, Kitty animation and idle compression. In
`src/renderer/generic.zig`, `updateFrame` respects synchronized output
(mode 2026), advances image animation and begins a `src/terminal/render.zig`
snapshot while holding the terminal lock. It ends the update after unlocking
so further work such as resolving styles can overlap I/O. The I/O thread
has a synchronized-output reset timer. Preserve this separation for programs
that update the screen in batches.

### Fonts and glyphs

The Linux default in `src/font/backend.zig` uses Fontconfig for discovery
and FreeType for rasterization. `src/font/CodepointResolver.zig` and
`Collection.zig` resolve fallback faces. `shaper/run.zig` groups cells into
runs and `shaper/harfbuzz.zig` applies OpenType features and maps clusters,
including ligatures, to grid positions. Each renderer has a run cache
(`shaper/Cache.zig`). The app's `SharedGridSet.zig` references grids by
font configuration. A `SharedGrid.zig` protects font lookup, cached glyphs
and greyscale and colour atlases with a read/write lock. A font or scale
change can require another grid.

The renderer checks atlas modification counters before synchronizing each
frame's textures. Sharing a CPU grid does not eliminate per-renderer GPU
costs. Replacing shaping alone risks cell-width drift, incorrect fallback,
broken ligatures or stale atlas references. Verify emoji, Nerd Font icons,
combining clusters, double-width text and cursor positioning at multiple scales.

### GPU and GTK

`Surface.init` creates the shared device on first use. GTK supplies its
EGL display where available. `src/renderer/opengl/Device.zig` otherwise
requests a surfaceless display. `src/renderer/OpenGL.zig` requires OpenGL
4.3, binds each surface's own context on its render thread and selects
three in-flight frame slots. The generic swap chain
uses a semaphore to guard reuse of buffers, textures and targets.
`OpenGL.present` attempts DMA-BUF export when presentation is healthy.
`src/apprt/gtk/class/render_surface.zig` takes the latest frame at GTK
snapshot time, builds a GDK texture and releases plane descriptors via a
destroy callback. Replaced pending frames and displayed textures have
different lifetimes.

If export or GDK import fails, the renderer can read pixels back for a
GDK memory texture. This fallback still requires a working GL context.
Record GL driver, display backend and presentation path when comparing
CPU and throughput. A software-rendered virtual display is useful for
functional tests but cannot establish Intel GPU performance.

### Kitty graphics

`StreamHandler.apcEnd` passes Kitty APC commands to `Terminal.kittyGraphics`.
Under `src/terminal/kitty/`, `graphics_command.zig` parses commands,
`graphics_exec.zig` runs transmissions, placement, animation and deletion,
`graphics_image.zig` handles decoded bytes and `graphics_storage.zig`
tracks screen-local data. The application uses Wuffs for PNG decoding
(`src/terminal/sys.zig`). The render state resolves visible placements,
including Unicode placeholders. `src/renderer/image.zig` tracks generations,
sorts placements by layer, uploads new or changed textures and releases
obsolete ones. A reused image ID can carry different pixels.

Verify visual output with a known colour pattern, then replace the image
under the same ID, scroll, resize and delete it. Check pixels at each step.
Protocol replies alone cannot detect an upload, ordering or presentation bug.

## Input and desktop integration

- **Keyboard.** GTK's `class/surface.zig` filters events through an input
  method and handles composition. `src/apprt/gtk/key.zig`,
  `src/Surface.zig` (`keyCallback`, `encodeKey`) and `src/input/Binding.zig`
  handle translation and bindings. `src/input/key_encode.zig` and
  `kitty.zig` encode terminal input according to active modes. Keep press,
  repeat, release, consumed modifiers, preedit and committed text distinct.
- **Mouse and selection.** Surface callbacks map pointer events to cells or
  pixels and choose between application reporting and local interaction.
  `src/input/mouse_encode.zig` encodes reports. `src/terminal/SelectionGesture.zig`
  and `Selection.zig` track clicks, dragging, autoscroll and selected ranges.
  Test both forced selection and mouse-enabled TUIs.
- **Clipboard.** `src/termio/stream_handler.zig` receives OSC 52 and Kitty
  OSC 5522. The core surface applies access, copy-on-select and paste policy.
  GTK uses GDK clipboards, asynchronous reads and
  `class/clipboard_confirmation_dialog.zig`. Preserve primary selection,
  MIME negotiation, denial, confirmation and bracketed paste behaviour.
- **Wayland and X11.** `src/build/gtk.zig` discovers GTK targets with
  `pkg-config --variable=targets gtk4`. `-Dgtk-wayland` and `-Dgtk-x11`
  select compiled integrations. `src/apprt/gtk/winproto.zig` dispatches
  using the actual GDK display. `winproto/wayland.zig` checks layer-shell
  support for the quick terminal and handles activation. `winproto/x11.zig`
  sets the program class and handles X11 properties. Global shortcuts can
  require the desktop portal. Keep both backends available on the GNOME
  Wayland target. Check XWayland and a native X11 session separately.
- **Activation.** `src/apprt/gtk/ipc/DBus.zig` addresses a session bus name
  and object path for operations such as opening a tab in another process.
  The upstream default object path shares a prefix with embedded resources.
  For independent activation, keep the bus name and object path consistent
  with the new GTK application ID, including debug suffixes. Verify both
  terminals running together with single-instance mode enabled.
- **Configuration.** `Config.load` applies defaults, default files, CLI
  arguments, recursive `config-file` entries and finalization in sequence.
  Replay preserves the special `-e` command boundary. Upstream Linux loads
  `ghostty/config` then `ghostty/config.ghostty` below the XDG configuration
  root and may create a template if neither exists. See
  `src/config/file_load.zig`, `Config.zig` and `theme.zig`. Isolate both
  paths, theme discovery and edit actions. Keep compatibility with the
  existing syntax and make importing user settings explicit. GTK's
  `class/application.zig` can reload files or reevaluate existing conditional
  settings and propagate changes to the application or a surface.
- **Shell.** `src/termio/Exec.zig` sets the child environment and terminfo.
  `src/termio/shell_integration.zig` detects supported shells. For Zsh,
  it saves an existing `ZDOTDIR` and points the child at the integration.
  `src/shell-integration/zsh/.zshenv` restores that setting and sources the
  user's startup file and `ghostty-integration`. Hooks emit prompt and
  command boundaries via OSC 133. Check Powerlevel10k prompt timing,
  directory tracking and exit status with a real interactive shell. Preserve
  these scripts' GPL notices alongside the project's MIT attribution.

## What Rust can actually call

| Interface at this revision | Evidence | Implication |
| --- | --- | --- |
| Internal embedding API | `include/ghostty.h` calls itself libghostty-internal. Its platform enum has invalid, macOS and iOS entries. `build.zig` can emit internal libraries with runtime `none`. See `src/main_c.zig` and `src/apprt/embedded.zig`. | App, config and surface functions here give no supported Linux surface contract. A library built on Linux does not establish GTK embedding support. |
| Public VT module | `src/lib_vt.zig` exposes a Zig subset and C exports. `src/build/GhosttyZig.zig` builds the C ABI variant. `include/ghostty/vt.h` explicitly warns of instability. `build.zig` sets the default library version to `0.1.0-dev` independently of the desktop version. | Pin headers and library to the exact commit and build options. Use `zig build -Demit-lib-vt` with a private prefix for a library-only build. |
| Runtime scope | `src/terminal/c/terminal.zig` wraps a Zig terminal and `src/terminal/stream_terminal.zig` stream handler. The GTK program uses a separate application handler. | Even with the same engine, side effects and integration defaults require parity tests. |

For the default Linux VT build, the following groups appear in both the
headers under `include/ghostty/vt/` and the export list in `src/lib_vt.zig`.
`-Dvt-features` can remove symbols. Inspect the linked build before relying
on optional groups.

| Public surface | Work left to a host |
| --- | --- |
| `terminal.h` provides `ghostty_terminal_new`, `_vt_write`, `_resize`, `_scroll_viewport`, `_get`, `_set`, compression and lifecycle operations. | Allocate a PTY, spawn and reap the child, service I/O and resize the PTY. Install effects for replies (`GHOSTTY_TERMINAL_OPT_WRITE_PTY`), titles, notifications, clipboard and prompt events. Schedule compression. |
| `grid_ref*.h`, `selection.h`, `search.h`, `formatter.h` and `snapshot.h` cover grid access, gestures, search, text/VT/HTML output and terminal serialization. | Manage selection UX, persistent data, permissions and restoring actual processes or windows. |
| `key.h`, `mouse.h`, `focus.h`, `paste.h` and `unicode.h` expose protocol encoding, paste checks and width helpers. | Translate platform input, route shortcuts, synchronize encoder options with terminal modes, manage IME and consent. |
| `render.h` provides `ghostty_render_state_update`, split begin/end updates, dirty rows, styles, cursor and visible image placements. | Implement frame scheduling, synchronized-output holds and timeout, fonts, shaping, shaders, GPU caches and presentation. Clear dirty state only after successful consumption. |
| `kitty_graphics.h` exposes image pixels, placements, generations and animation ticks. | Set a nonzero `GHOSTTY_TERMINAL_OPT_KITTY_IMAGE_STORAGE_LIMIT`. Register a process-wide PNG decoder through `ghostty_sys_set` before use. Respect allocator ownership, choose permitted media and schedule animation. Draw the render-state list once. |

The native VT build sets Oniguruma off in `src/build/GhosttyZig.zig`.
`src/terminal/build_options.zig` derives tmux **control mode** from
Oniguruma and gates Kitty graphics separately. Running ordinary interactive
tmux inside a PTY is a different capability. Probe the build with
`ghostty_build_info`. Do not assume the desktop's defaults from its version.

### FFI risks and migration boundaries

1. Start with an optional, offline fixture reader. Feed a known VT byte
   stream to the library, format the result into caller-owned storage and
   compare text, grid state and expected replies with the upstream examples
   and fixtures. This tests the ABI without changing any interactive path.
2. Keep unsafe declarations private. Validate sizes, enum values, unions
   and alignment with `ghostty_type_json` in `types.h` and
   `zig build test-lib-vt-schema`. Mirror `GHOSTTY_INIT_SIZED`, use integer
   result codes that tolerate unknown values and map `GhosttyResult` to
   typed errors. `ghostty_terminal_vt_write` returns void. Inspect
   `GHOSTTY_TERMINAL_DATA_VT_PROCESSING_ERROR` for persistent processing
   failures and check expected effects separately.
3. Use one owner per handle and matching library frees. A formatter borrows
   its terminal. Image handles expire on terminal mutation and row views
   expire on render-state update. Copy data before queuing it across
   threads. Start with thread-confined handles. For a future concurrent
   design use exclusive access during `ghostty_render_state_begin_update`,
   then finish the snapshot after releasing the terminal lock.
4. Keep callback userdata alive and contain panics at the ABI. VT callbacks
   run synchronously and prohibit reentrant writes to that terminal.
   Clipboard replies must be made before callback return (`terminal.h`).
   A GTK read can finish asynchronously. A future adapter must resolve
   consent and cancellation without locking out the GUI or retaining
   callback pointers past their lifetime. This is an explicit integration
   risk for any frontend replacement.

Packaging, application identity and offline tooling are the smallest
independently reversible changes. New desktop integrations can be explored
behind the existing GTK action boundary after validation. Keep the PTY
pipeline, shared state, font grid, renderer and presentation lifecycle
together until a prototype can demonstrate feature parity, cleanup and a
measurable benefit on the target machine.

## Build inputs to check on every sync

- `build.zig.zon` specifies Zig 0.17.0. Use the same compiler, optimization,
  target CPU and linkage choices for both builds. Retain SIMD. Check
  available memory, swap and disk before building sequentially.
- The Git checkout checks GTK **4.18+**, libadwaita **1.7+** and
  blueprint-compiler **0.20+** in `src/apprt/gtk/gtk_version.zig`,
  `adw_version.zig` and `build/blueprint.zig`. The Blueprint check is
  stricter than the version listed in upstream `HACKING.md`.
- `src/build/SharedDeps.zig` integrates the GTK stack, EGL, X11 headers,
  Wayland protocols and client, dynamically linked gtk4-layer-shell,
  Fontconfig, FreeType, HarfBuzz, image dependencies and SIMD libraries.
  Keep layer-shell before wayland-client in the link order. The Zig package
  graph uses pinned downloads and local packages. Check pkg-config, GLib
  resource tools, `tic` for terminfo and `msgfmt` for gettext catalogues.
- `src/build/GhosttyResources.zig` generates desktop, D-Bus and systemd
  metadata and installs icons, shell integration and other resources.
  Match the runtime ID in `src/apprt/gtk/build/info.zig`. Use a dedicated
  prefix, as terminfo, completions, library headers and file-manager
  extensions can otherwise collide. In upstream release builds
  `src/os/resourcesdir.zig` checks inherited `GHOSTTY_RESOURCES_DIR`
  before executable-relative discovery. Test launches from inside Ghostty
  as well as from the desktop.

## Phase 1 implementation boundaries

- The Linux GTK executable is `alpaca-terminal`. The runtime ID, object path,
  resource namespace, X11 class, icon, app metadata, launcher and service
  templates share the Alpaca identity. D-Bus ownership is tested with two
  real single-instance processes on a private session bus. A separate
  optional user launcher uses an absolute path without registering services.
- `src/config/file_load.zig` and `theme.zig` select the Alpaca XDG directory.
  There is no automatic Ghostty import. The application also separates SSH
  cache and crash data. Resource discovery accepts
  `ALPACA_TERMINAL_RESOURCES_DIR` and defaults to the private tree. A parent
  Ghostty's resource override must not select another installation.
- Keep the tree intact. Its `share/ghostty` layout, terminfo and child
  `GHOSTTY_*` variables support existing tools. SSH wrappers call the
  private binary. `ALPACA_VERSION` drives the GTK version. The child sees
  `TERM_PROGRAM=ghostty`, `TERM_PROGRAM_VERSION=1.4.0` and the independent
  `ALPACA_TERMINAL_VERSION`. Revisit these values on every sync. Keep
  completions and development files out of shared prefixes.
- No changes to parsing, input encoders, font shaping, GPU scheduling, PTY
  management or terminal state. The process backend change is confined to
  version metadata in the child environment. The fork targets Linux. Shared
  path and shell-script changes have no non-Linux compatibility claim.

The downloaded Ghostty and Alpaca x86-64 shared VT libraries each exported
211 distinct `ghostty_*` names with identical lists. Neither list included
`ghostty_app_new` or `ghostty_surface_new`. Reproduce for each prefix with
`nm -D --defined-only "$prefix/lib/libghostty-vt.so" | awk '{print $3}' | grep '^ghostty_' | sort -u`.
Matching symbol names leave signatures, layouts, callback ordering and
lifetimes unverified. A Rust tool should check those explicitly.

A [small isolated test](benchmarks/vt.py) used Python's standard ctypes
module to call each x86-64 desktop build's actual shared VT library.
The installed terminal.h matched the checkout. Both accepted UTF-8 split
across writes, restored cursor state after an alternate screen and reflowed
43 columns of text after shrinking from 80 to 32 columns. A synchronous
write callback returned all three expected cursor reports and the processing
error flag remained clear. This demonstrates one usable C boundary and
provides a regression fixture for a future Rust test. It does not validate
the full ABI or provide a Linux application interface.

## Offline Rust VT harness

[The harness](tools/vt-harness/README.md) runs in its own process without
a PTY, display, file export or network. The application has no dependency
on Rust. The supported build is native x86-64 GNU/Linux, Zig 0.17.0
release-fast, baseline CPU, default desktop VT features at Ghostty
83fb95624 or the unchanged VT interface in Alpaca b7c6862cc.

- build.rs checks the extracted headers against include/ghostty.
  verify.py compares the sorted set of 211 ghostty_* exports and the
  exact ghostty_type_json bytes to reviewed SHA-256 fingerprints. The
  hashes cover a specific build configuration. They do not certify ABI
  stability. A C fixture validates six signatures, the write callback,
  enum widths, size and alignment, exercises a failing allocator, and
  emits the Rust constants from the installed headers.
- src/terminal.rs contains the unsafe boundary. One non-cloneable owner
  holds a thread-confined opaque pointer and a separate stable reply
  allocation. Construction checks the result and non-null handle before
  registering userdata and the callback. Partial setup drops the owner.
  Drop clears the callback and userdata before freeing the terminal,
  retaining the context until free returns even on cleanup failure.
- The option setter receives the callback address directly. This assumes
  the pinned Linux function pointer representation. The synchronous
  callback only copies into a 4 KiB buffer, without allocation, unwinding
  or reentry. Rust lends the captured bytes until the next mutation.
  The screen getters return copied u16 values. The bool flag is read into
  one byte after each void VT write and resize. Other results preserve
  numeric library errors. The tool rejects zero dimensions, more than
  one million cells and oversized input or replies.
- The fixture splits a UTF-8 code point, changes screens, checks cursor
  restoration, resizes with a 9×18 pixel cell and records three replies.
  CI checks fixed expectations and independently executes benchmarks/vt.py
  through ctypes on the same library. This tests binding agreement on one
  engine. It cannot substitute for independent engine tests, whole-screen
  equivalence or GTK validation.

## Optional native launcher registration

Launcher registration is a separate process with no VT or GTK linkage.
The Python and Rust tools operate on the same executable symlink and
desktop file, with the alpha layout and absolute private-prefix paths.
They lock managed directories and publish a complete, validated desktop
file before creating the link. Uninstall removes the link first, so after
interruption a matching desktop-only entry can be completed or removed.
Both reject mismatches. The Rust build uses the standard library plus
Linux libc calls for directory locking, user identity and executability.
See [build and recovery](tools/launcher-registration/README.md).

## M2 offline scrollback inspection

`Surface.writeScreenFile` resolves a selection in the active Zig PageList
and calls ScreenFormatter under `renderer_state.mutex`. Its 4 KiB file
writer may flush during traversal. The final flush happens after unlock.
PTY writes, resize, renderer updates and compression also need the
terminal lock. Moving the same synchronous callback into a Rust caller
would leave traversal, page restoration and destination backpressure in
that critical section.

The verified C SDK can resolve the first and last retained history rows
with two history-tagged grid lookups. The offline adapter uses that
selection with the SDK formatter while its Rust owner exclusively borrows
the terminal. The formatter and borrowed callback bytes die within this
window. The callback uses a bounded byte count and stops on sink failure.
It does not retain page pointers or output. In plain text the SDK can
unwrap soft wraps. VT retains styling and HTML escapes text. The fixture
covers a resize before export rather than resize concurrent with export.

The renderer's dirty-row state describes work for presentation. It does
not identify all retained history pages or an immutable history revision.
Tracked grid pins follow some mutations but are not leases on page data.
A whole-screen `Screen.clone` copies page content, and the C snapshot
encoder serializes terminal state while the caller prevents mutations.
Both have different memory or lock costs from borrowing a few history
endpoints. Even a read-only view can restore compressed history pages.
The [measurements](BENCHMARK.md#m2-offline-scrollback) quantify that cost.

Zsh integration emits OSC 133 prompt, input, output and completion events,
and OSC 7 for the working directory. The C parser can report four event
types synchronously, with optional command text and exit code, and the
current reported working directory is queryable separately. The bundled
Zsh preexec sends a bare output-start marker. The application handler
posts start/stop surface messages and the screen stores prompt/cell
semantics. Neither is a historical command record with a stable ID,
command line, exit status and directory per row. The same control
sequences can be written by ordinary PTY programs. Future consumers
would need to capture metadata at ingestion, bound its lifetime and
tolerate missing, repeated or inaccurate events.

A next comparison should stay in a private test process using equivalent
fixtures and the existing Zig formatter as baseline. Try a bounded owned
page window with a reflow/eviction validity check. Preserve formatter
state across windows and measure mutex holds, first-byte latency, memory,
and behavior under writer backpressure and active PTY output. A failed
window must yield a failed capture with no committed partial result.

### Bounded history windows

The offline row-range probe at 6241b273d found that concatenating independent
SDK formatter selections changes byte output for plain, VT and HTML.
PageListFormatter carries trailing row and cell state across page boundaries,
normalizes a wide-character spacer at the selection end and flushes trailing
VT rows once. Selection formatters recreated for each window cannot carry
that state. The probe creates fresh endpoints after resize or history
trimming and drops the formatter before either mutation.

The Zig PageList already has `Node.pagePreservingState`. It lends a
resident page while the caller owns exclusive access to the list, or
decodes a compressed page into an independent aligned allocation.
`PreservedPage.deinit` frees the second representation. This can avoid
recommitting the source mapping and avoids a recompression pass altogether.
The existing Zig unit test covers borrowed and owned pages and allocation
failure. The pinned C formatter traverses `node.page()`, which restores
the live mapping and frees the encoded copy. It does not expose the
preserved representation. Restoring a node alone does not increment the
PageList compression activity serial, so an idle pass may not be
scheduled merely because an export finished.

A production prototype would need to carry formatter state across
windows and bound both page ownership and output staging. Encode one
preserved page into bounded scratch or copy one page while locked,
then deliver the staged bytes outside the renderer mutex. A resident
borrow cannot cross unlock. A worker must never keep a PageList pin or
C grid reference as an immutable lease. Tracked positions can move on
reflow and become stale on eviction, while the compression activity serial
tracks compression scheduling rather than snapshot validity.

Before releasing the lock between windows, a native prototype needs a
validated content revision for the relevant history prefix. Append-only PTY
activity may leave that prefix unchanged. Trimming, erase, reflow,
screen changes and closure can invalidate it. Cancel and discard the
staged destination on uncertainty, cancellation or writer failure. A
one-window staging cap also needs a policy for a page whose escaped VT or
HTML representation exceeds the cap. Whole-screen clone is unsuitable
for evaluating bounded overhead. The native experiment requires a fresh
guarded application build for lock timing and UI-thread responsiveness.

### Preserved-page experiment

The offline Zig experiment shares PageListFormatter's traversal and
trailing state. It acquires each page under one mutex, formats it, then
releases its scratch storage before walking to the next page. The
wide-character endpoint lookup also uses a preserved page. Resident
pages are borrowed only during the locked traversal.

The staging variant keeps the same continuous traversal and writes owned
formatted bytes after unlock. The file writer needs neither a pin nor a
palette reference after unlock. This preserves a single capture even
while terminal output resumes. The allocation scales with serialized
output and formatting still holds the mutex. The
[paired measurements](BENCHMARK.md#preserved-zig-pages) show a cost for
resident history. Keep whole-output staging in the experiment only.
Releasing between bounded windows still requires a validated history
revision and a policy for concurrent mutation or eviction.

### GTK file export

Screen, history and selection file actions use the shared
`PageListFormatter` for selection geometry, styles and trailing state.
A history selection starts and ends under the renderer mutex, as do
the active-screen check and color lookups. The same lock serializes PTY
output, pruning, resize and compression until formatting finishes.
Resident pages are borrowed. Compressed pages use an aligned scratch
mapping that grows only when a larger page is encountered. Each decode
view ends before the buffer is reused. The exporter needs no
history-sized allocation.

File creation, the final buffered flush and path delivery occur outside
the mutex. Buffer spills during formatting can still block while it is
held. Releasing the lock for each spill would expose borrowed page and
palette data to mutations. The whole-output staging experiment paid a
memory and throughput cost. Keep the 4 KiB writer and the continuous
locked capture until a bounded, owned snapshot has comparable evidence.

The GTK binding is synchronous. Close and resize events from its main
loop wait for the binding to return. A decode allocation failure or any
writer error unwinds through the same lock and temporary-file cleanup.
The completed file is retained only after successful path delivery.
The separate instrumented artifact at `038b0421b` supplies the Linux
`ALPACA_EXPORT_PROBE` modes for private comparisons. Production source
uses the preserved formatter directly. See the
[promotion audit](docs/M2-PROMOTION.md) for ownership, error cleanup
and the validation boundary.

### VT cell batching

The M2 candidate reuses the packed cell field mask for groups of eight
narrow codepoints with the active style. Each codepoint must fit in one
nonzero ASCII byte. The formatter checks the entire group and remaining
buffer space before committing any bytes. A failed check leaves the
ordinary run logic at the same cell, including style transitions, CUF
for blanks, grapheme encoding and wide spacers. Point tracking, codepoint
remapping and pages with hyperlinks retain their existing logic.

This optimization applies to untracked VT output in the shared formatter,
including callers outside the GTK export binding. It adds no allocation,
ABI or ownership transfer. The [latency study](BENCHMARK.md#m2-resident-vt-export-follow-up)
covers the GTK binding.
