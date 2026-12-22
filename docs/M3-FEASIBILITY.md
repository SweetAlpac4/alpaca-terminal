# M3 native frontend feasibility

This is a source audit of the GTK path at `038b0421b` and its Ghostty
pin `83fb95624`. The objective is a Linux frontend boundary with an
independent correctness test. See the [architecture](../ARCHITECTURE.md)
for the current thread and process model.

## Ownership and interfaces

```mermaid
flowchart LR
    GTK[GTK and GDK] --> Input[Surface bindings and input encoders]
    Input --> PTY[PTY and child supervision]
    PTY --> VT[Zig terminal and page state]
    VT --> Snapshot[Viewport render state]
    Snapshot --> Draw[Font shaping and OpenGL]
    Draw --> GTK
    C[Pinned libghostty-vt render API] --> Pilot[Offline snapshot replay]
    Snapshot -. same engine representation .-> C
```

| Boundary | Current owner and contract | Independent replacement cost |
|---|---|---|
| GTK application and policy | `src/apprt/gtk/App.zig` runs the GTK main loop. The application, window, tab and split classes own activation, config application, focus, accessibility, clipboard permission and widget lifetime. Surface bindings call the core through `src/apprt/action.zig`. | High. Actions also run asynchronously through the core app mailbox. Preserve single-instance behavior and surface identity through rearrangement. |
| Native events and windows | `src/apprt/gtk/class/surface.zig` handles GTK event and input-method callbacks. `src/apprt/gtk/key.zig` and `winproto/{wayland,x11}.zig` handle backend translation and protocol integration. | High for a replacement. IME preedit, committed text, release events, scaling, layer shell, activation and portal behavior remain frontend responsibilities. |
| Zig terminal core | `src/terminal/Terminal.zig`, `Screen.zig` and `PageList.zig` hold terminal state. The native parser handler in `src/termio/stream_handler.zig` posts app side effects that the C terminal wrapper exposes through different callbacks. | Low for isolated inspection. High for changing the shipping engine contract. Treat screen and page references as borrowed under terminal exclusivity. |
| Rendering and fonts | `src/terminal/render.zig` builds a viewport snapshot. `src/renderer/generic.zig` begins it under the terminal lock and finishes it after release. The OpenGL renderer owns draw and texture state. The GTK render widget consumes DMA-BUF or CPU frames and owns GDK texture lifetimes. Fontconfig, FreeType and HarfBuzz sit behind the font grid and atlas caches. | Low to observe a completed snapshot. High to replace shaping, damage tracking or presentation. A public render state exposes cells and image data. A consumer must still shape text and own the GPU resources. |
| PTY and input | `src/termio/Exec.zig` supervises the child, reads the master and feeds the terminal. `src/termio/Thread.zig` services writes, resizes and timers. `src/Surface.zig` resolves bindings and live modes before passing normalized events to the encoders. | Low for byte-level encoder replay. High for PTY ownership or a complete input adapter. Preserve controlling terminal, process groups, resize ordering, backpressure and GTK composition. |
| C ABI and Rust | `include/ghostty/vt.h` exposes the pinned, unstable VT ABI, including key and mouse encoders and render state. `include/ghostty.h` declares a separate internal surface API whose platform enum contains macOS and iOS. The retained Linux VT library exports render-state functions. | A Rust process can independently replay a synthetic VT stream with matching headers and library. A Linux surface wrapper would need its own reviewed Zig boundary and lifetime contract. |

## Candidate ranking

Independence describes how much of the experiment can run in a separate
process using the pinned VT ABI. The benefit column lists a measurement
to establish before shipping any replacement.

| Rank | Candidate | Benefit to measure | Complexity | Compatibility risk | Independence |
|---|---|---|---|---|---|
| 1 | Read-only render snapshot consumer | Detect stale dirty rows, style resolution and snapshot lifetime defects. Measure begin/end time and per-viewport storage. | Low | Low offline | High with the verified SDK |
| 2 | Native input encoder adapter | Reduce whole-event cost including mode refresh and PTY delivery, or catch protocol divergences. The existing offline caller timings overlap. | Medium | High once GTK composition and live modes cross the boundary | High for codec replay, low in the app |
| 3 | Window/pane command routing | Reduce tab/split churn or improve state teardown and focus latency. | High | High | Low. Core surface lifetimes and GTK policy are coupled. |
| 4 | Frame presentation adapter | Reduce frame delivery latency, buffer copies or GPU residency. | High | High | Low. GL ownership, GDK texture fences and backend fallback interact. |
| 5 | PTY supervisor | Reduce wakeups or make child reaping more reliable. | High | Very high | Low. I/O, stream effects and resize share an ordering contract. |
| 6 | Shaping, fonts and rendering engine | Improve frame latency or memory while keeping glyph, scale and Kitty fidelity. | Very high | Very high | Low. Font and GPU caches are part of surface and frame ownership. |

## Smallest pilot

Add an offline single-viewport snapshot replay using the verified Linux
SDK. Start with a small C consumer of `ghostty_render_state_begin_update`
and `ghostty_render_state_end_update`. Use a fixture fed to two independent
terminals. On one, use the single-call update. On the other, complete the
begin call under exclusive terminal access, mutate the terminal before
end, then compare to the reference frame taken at the same pre-mutation
point. Compare the following frame as well. This tests the split ownership
contract. Compare a small set of checked expected records independently
to avoid treating agreement between two SDK entry points as correctness.

Use fixed viewport sizes, accumulated dirty regions, resize, scroll,
alternate screen, Unicode graphemes, wide cells, palette and cursor changes.
Copy only needed cell fields into bounded test-owned records and consume
views before the next update. Clean dirty state after a successful
comparison. A failed allocation or incomplete update must prevent partial
publication and allow safe disposal of both handles. Leave drawing, GTK,
PTY, fonts and Kitty pixel presentation in the existing app. A later
probe can add copied image metadata after the cell contract passes.

**Accept** if expected fields and dirty transitions match, the deliberate
stale-frame or skipped-clean negative fixture fails, memory stays bounded
through repeated resize, and an allocation refusal leaves teardown safe.
Record separate begin/end times, serialized bytes and peak/settled PSS
under equivalent paired replays. Require a measured production benefit
and a reviewed surface lifetime contract before any runtime adapter.
Add a Rust consumer only if it buys a tested ownership or coverage
benefit over the C fixture without changing the record contract.

**Rollback** by removing the standalone fixture and its optional validation
entry. The shipping dependency graph and executable remain independent of
the pilot. Porting the GTK frontend requires a separate decision.
