const std = @import("std");
const vt = @import("ghostty-vt");
const Io = std.Io;

// Same input and grid as the GTK export-action.py benchmark.
const row = "\x1b[38;2;10;20;30mexport e\u{301} 界 🙂 <&> " ++
    "012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789" ++
    "\x1b[0m\r\n";
const block = block: {
    @setEvalBranchQuota(10_000);
    var result: [128 * row.len]u8 = undefined;
    for (0..128) |i| @memcpy(result[i * row.len ..][0..row.len], row);
    break :block result;
};
const Mode = enum { live, preserved, staged };
const History = enum { resident, compressed };

const CompetingOutput = struct {
    io: Io,
    stream: *vt.TerminalStream,
    mutex: *Io.Mutex,
    export_started: Io.Event = .unset,
    waiting: Io.Event = .unset,
    wait_ns: i96 = 0,
    duration_ns: i96 = 0,

    fn run(self: *CompetingOutput) void {
        self.export_started.waitUncancelable(self.io);
        const start = Io.Clock.awake.now(self.io);
        self.waiting.set(self.io);
        self.mutex.lockUncancelable(self.io);
        const acquired = Io.Clock.awake.now(self.io);
        for (0..32) |_| self.stream.nextSlice(&block);
        self.mutex.unlock(self.io);
        self.wait_ns = start.durationTo(acquired).nanoseconds;
        self.duration_ns = start.durationTo(Io.Clock.awake.now(self.io)).nanoseconds;
    }
};

fn compressedCount(pages: *const vt.PageList) usize {
    var count: usize = 0;
    var current = pages.pages.first;
    while (current) |node| : (current = node.next) {
        count += @intFromBool(node.storage() == .compressed);
    }
    return count;
}

pub fn main(init: std.process.Init) !void {
    const io = init.io;
    const args = try init.minimal.args.toSlice(init.arena.allocator());
    if (args.len != 7) return error.ExpectedModeHistoryFormatRowsLoadPath;
    const mode = std.meta.stringToEnum(Mode, args[1]) orelse return error.InvalidMode;
    const history = std.meta.stringToEnum(History, args[2]) orelse return error.InvalidHistory;
    const emit = std.meta.stringToEnum(vt.formatter.Format, args[3]) orelse return error.InvalidFormat;
    const rows = try std.fmt.parseInt(usize, args[4], 10);
    const load = std.mem.eql(u8, args[5], "active");
    if (!load and !std.mem.eql(u8, args[5], "idle")) return error.InvalidLoad;

    // Use the page allocator for owned decode and output so freed mappings can
    // be observed immediately. The terminal uses the normal process allocator.
    const scratch = std.heap.page_allocator;
    var terminal: vt.Terminal = try .init(io, init.gpa, .{
        .cols = 79,
        .rows = 21,
        .max_scrollback_bytes = 50_000_000,
        .colors = .{
            // Defaults from the isolated Xvfb GTK reference. The formatter
            // emits the foreground and background OSCs at page boundaries.
            .foreground = .init(.{ .r = 0xff, .g = 0xff, .b = 0xff }),
            .background = .init(.{ .r = 0x28, .g = 0x2c, .b = 0x34 }),
            .cursor = .unset,
            .palette = .default,
        },
    });
    defer terminal.deinit(init.gpa);
    var stream = terminal.vtStream();
    defer stream.deinit();
    for (0..rows / 128) |_| stream.nextSlice(&block);
    stream.nextSlice(block[0 .. (rows % 128) * row.len]);
    if (history == .compressed) _ = terminal.compress(.full);

    const file = try Io.Dir.cwd().createFile(io, args[6], .{
        .permissions = .fromMode(0o600),
        .exclusive = true,
    });
    defer file.close(io);
    var file_buf: [4096]u8 = undefined;
    var file_writer = file.writer(io, &file_buf);
    var buffer: Io.Writer.Allocating = .init(scratch);
    defer buffer.deinit();
    var mutex: Io.Mutex = .init;
    var competing = CompetingOutput{ .io = io, .stream = &stream, .mutex = &mutex };
    const actor = if (load) try std.Thread.spawn(.{}, CompetingOutput.run, .{&competing}) else null;
    var joined = false;
    defer if (actor != null and !joined) {
        competing.export_started.set(io);
        actor.?.join();
    };
    var signal_buf: [1024]u8 = undefined;
    var stdout = Io.File.stdout().writer(io, &signal_buf);
    const pages = &terminal.screens.active.pages;
    const cold_before = compressedCount(pages);
    if (history == .compressed and cold_before == 0) return error.ExpectedCompressedPages;
    try stdout.interface.writeAll("ready\n");
    try stdout.interface.flush();
    // Wait for the sampler to record pre-export memory.
    var go: [1]u8 = undefined;
    if (try Io.File.stdin().readStreaming(io, &.{&go}) != 1) return error.SamplerClosed;

    const start = Io.Clock.awake.now(io);
    const cpu = Io.Clock.cpu_process.now(io);
    const locked = Io.Clock.awake.now(io);
    const unlocked: Io.Timestamp = unlocked: {
        mutex.lockUncancelable(io);
        defer mutex.unlock(io);
        if (load) {
            competing.export_started.set(io);
            competing.waiting.waitUncancelable(io);
        }
        // Match Surface.writeScreenFile's history selection and options.
        const screen = terminal.screens.active;
        const selection = vt.Selection.init(
            pages.getTopLeft(.history),
            pages.getBottomRight(.history) orelse return error.NoHistory,
            false,
        ).ordered(screen, .forward);
        const opts: vt.formatter.Options = .{
            .emit = emit,
            .unwrap = true,
            .trim = false,
            .background = terminal.colors.background.get(),
            .foreground = terminal.colors.foreground.get(),
            .palette = &terminal.colors.palette.current,
        };
        switch (mode) {
            .live => {
                var fmt: vt.formatter.ScreenFormatter = .init(screen, opts);
                fmt.content = .{ .selection = selection };
                try fmt.format(&file_writer.interface);
            },
            .preserved, .staged => {
                var fmt: vt.formatter.PageListFormatter = .init(pages, opts);
                fmt.top_left = selection.topLeft(screen);
                fmt.bottom_right = selection.bottomRight(screen);
                try fmt.formatPreservingPages(
                    if (mode == .staged) &buffer.writer else &file_writer.interface,
                    scratch,
                );
                if (compressedCount(pages) != cold_before) return error.ChangedPageStorage;
            },
        }
        break :unlocked Io.Clock.awake.now(io);
    };
    if (mode == .staged) try file_writer.interface.writeAll(buffer.written());
    try file_writer.interface.flush();
    const complete = Io.Clock.awake.now(io);
    const capacity = buffer.writer.buffer.len;
    buffer.deinit();
    buffer = .init(scratch);
    if (actor) |thread| {
        thread.join();
        joined = true;
    }
    const cpu_ns = cpu.durationTo(Io.Clock.cpu_process.now(io)).nanoseconds;
    try stdout.interface.print(
        "{{\"lock_ns\":{d},\"export_ns\":{d},\"wait_ns\":{d},\"load_ns\":{d},\"cpu_ns\":{d},\"staged_capacity\":{d},\"compressed_pages\":{d}}}\n",
        .{
            locked.durationTo(unlocked).nanoseconds,
            start.durationTo(complete).nanoseconds,
            competing.wait_ns,
            competing.duration_ns,
            cpu_ns,
            capacity,
            cold_before,
        },
    );
    try stdout.interface.flush();
    // Keep terminal memory live for post-export sampling.
    if (try Io.File.stdin().readStreaming(io, &.{&go}) != 1) return error.SamplerClosed;
}
