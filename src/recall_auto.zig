//! Bound a passive observation of an integrated Zsh execution window.
//! VT actions carry no writer identity. The viewer labels all text from
//! this source as unverified, and known ambiguity discards the text.
const std = @import("std");
const recall = @import("recall.zig");
const encoding = @import("os/string_encoding.zig");
const linux = std.os.linux;

pub const Capture = struct {
    channel: recall.Channel,
    fd: ?linux.fd_t = null,
    input_epoch: u32 = 0,
    started: i64 = 0,
    command: [recall.max_command]u8 = undefined,
    command_len: usize = 0,
    cwd: [recall.max_cwd]u8 = undefined,
    cwd_len: usize = 0,
    output: [recall.max_output]u8 = undefined,
    output_len: usize = 0,
    output_kind: recall.Output = .text,
    carriage_return: bool = false,
    line_start: usize = 0,
    prompt_redraw: enum { none, space, done } = .none,

    pub fn reset(self: *Capture) void {
        if (self.fd) |fd| _ = linux.close(fd);
        self.fd = null;
        self.output_len = 0;
    }

    pub fn start(
        self: *Capture,
        io: std.Io,
        options: []const u8,
        epoch: u32,
        ambiguous: bool,
    ) void {
        self.reset();
        const command = field(options, "cmd") orelse return;
        var writer: std.Io.Writer = .fixed(&self.command);
        encoding.urlPercentDecode(&writer, command) catch return;
        self.command_len = writer.buffered().len;
        if (self.command_len == 0 or !recall.Record.isText(writer.buffered())) return;

        self.cwd_len = 0;
        if (field(options, "cwd")) |cwd| {
            writer = .fixed(&self.cwd);
            if (encoding.urlPercentDecode(&writer, cwd)) |_| {
                if (recall.Record.isText(writer.buffered())) self.cwd_len = writer.buffered().len;
            } else |_| {}
        }

        self.fd = self.channel.connect() catch return;
        self.started = std.Io.Timestamp.now(io, .real).toSeconds();
        self.input_epoch = epoch;
        self.carriage_return = false;
        self.line_start = 0;
        self.prompt_redraw = .none;
        self.output_kind = if (ambiguous) .ambiguous else .text;
    }

    pub fn discard(self: *Capture, kind: recall.Output) void {
        self.output_len = 0;
        self.output_kind = kind;
    }

    pub fn observe(self: *Capture, comptime action: anytype, value: anytype, epoch: u32) void {
        if (self.fd == null or self.output_kind != .text) return;
        if (epoch != self.input_epoch) {
            self.discard(.ambiguous);
            return;
        }
        switch (action) {
            .print => self.codepoint(value.cp),
            .print_slice => for (value.cps) |cp| self.codepoint(cp),
            .linefeed => {
                self.carriage_return = false;
                self.append("\n");
                self.line_start = self.output_len;
            },
            .carriage_return => {
                switch (self.prompt_redraw) {
                    .space => self.prompt_redraw = .done,
                    .done => self.discard(.ambiguous),
                    .none => {
                        if (self.carriage_return) self.discard(.ambiguous);
                        self.carriage_return = true;
                    },
                }
            },
            .horizontal_tab => self.append("\t"),
            // These display metadata and styling actions can accompany
            // ordinary foreground output and shell prompt hooks.
            .window_title, .report_pwd, .cursor_style, .set_attribute, .semantic_prompt => {},
            else => self.discard(.ambiguous),
        }
    }

    fn codepoint(self: *Capture, cp: u32) void {
        if (self.output_kind != .text) return;
        // U+FFFD can also mean the VT decoder replaced invalid input.
        if (cp > 0x10ffff or cp == 0xfffd or cp < 32 or (cp >= 127 and cp <= 159)) {
            self.discard(.non_text);
            return;
        }
        // PROMPT_SP may emit a default percent/hash, padding, and CR SPACE
        // CR before precmd runs. This erases the placeholder row. Accept
        // that trailing redraw only when the exact visible pattern matches.
        if (cp == ' ' and self.carriage_return and self.prompt_redraw == .none) {
            const row = self.output[self.line_start..self.output_len];
            if (row.len >= 2 and (row[0] == '%' or row[0] == '#') and
                std.mem.findNone(u8, row[1..], " ") == null)
            {
                self.carriage_return = false;
                self.prompt_redraw = .space;
                return;
            }
        }
        var bytes: [4]u8 = undefined;
        const len = std.unicode.utf8Encode(@intCast(cp), &bytes) catch {
            self.discard(.non_text);
            return;
        };
        self.append(bytes[0..len]);
    }

    fn append(self: *Capture, bytes: []const u8) void {
        if (self.carriage_return or self.prompt_redraw != .none) {
            self.discard(.ambiguous);
            return;
        }
        const end = self.output_len + bytes.len;
        if (end > self.output.len) {
            self.discard(.too_large);
            return;
        }
        @memcpy(self.output[self.output_len..end], bytes);
        self.output_len = end;
    }

    pub fn finish(self: *Capture, exit_code: ?u8, epoch: u32, busy: bool) void {
        const fd = self.fd orelse return;
        defer self.reset();
        const code = exit_code orelse return;
        if (epoch != self.input_epoch or busy or self.carriage_return or self.prompt_redraw == .space)
            self.discard(.ambiguous);
        if (self.output_kind == .text and self.prompt_redraw == .done) self.output_len = self.line_start;
        self.channel.send(fd, .{
            .started = self.started,
            .exit_code = code,
            .command = self.command[0..self.command_len],
            .cwd = self.cwd[0..self.cwd_len],
            .output = self.output[0..self.output_len],
            .output_kind = self.output_kind,
            .automatic = true,
        }) catch {};
    }
};

pub fn field(options: []const u8, key: []const u8) ?[]const u8 {
    var parts = std.mem.splitScalar(u8, options, ';');
    while (parts.next()) |part| {
        const sep = std.mem.indexOfScalar(u8, part, '=') orelse continue;
        if (std.mem.eql(u8, part[0..sep], key)) return part[sep + 1 ..];
    }
    return null;
}

test "capture boundaries normalize CRLF and withhold interactive output" {
    const channel = try recall.Channel.init(std.testing.io);
    const listener = try channel.listen();
    defer _ = linux.close(listener);
    var capture: Capture = .{ .channel = channel };
    defer capture.reset();
    capture.start(std.testing.io, "cmd=printf%20test;cwd=/tmp/a%3Bb", 2, false);
    capture.codepoint('λ');
    capture.observe(.carriage_return, {}, 2);
    capture.observe(.linefeed, {}, 2);
    capture.finish(7, 2, false);
    var buffer: [recall.max_packet]u8 = undefined;
    const record = (try channel.receive(listener, &buffer)).?;
    try std.testing.expect(record.automatic);
    try std.testing.expectEqualStrings("λ\n", record.output);
    try std.testing.expectEqualStrings("/tmp/a;b", record.cwd);
    try std.testing.expectEqual(7, record.exit_code);

    capture.start(std.testing.io, "cmd=interactive", 5, false);
    capture.observe(.print, .{ .cp = @as(u21, 'x') }, 6);
    capture.finish(0, 6, false);
    const interactive = (try channel.receive(listener, &buffer)).?;
    try std.testing.expectEqual(.ambiguous, interactive.output_kind);
    try std.testing.expectEqualStrings("", interactive.output);
}

test "capture omits only a complete trailing prompt placeholder redraw" {
    const channel = try recall.Channel.init(std.testing.io);
    const listener = try channel.listen();
    defer _ = linux.close(listener);
    var capture: Capture = .{ .channel = channel };
    defer capture.reset();
    capture.start(std.testing.io, "cmd=printf", 0, false);
    capture.codepoint('x');
    capture.observe(.linefeed, {}, 0);
    for ("%       ") |cp| capture.codepoint(cp);
    capture.observe(.carriage_return, {}, 0);
    capture.codepoint(' ');
    capture.observe(.carriage_return, {}, 0);
    capture.finish(0, 0, false);
    var buffer: [recall.max_packet]u8 = undefined;
    const record = (try channel.receive(listener, &buffer)).?;
    try std.testing.expectEqualStrings("x\n", record.output);

    capture.start(std.testing.io, "cmd=progress", 0, false);
    for ("progress ") |cp| capture.codepoint(cp);
    capture.observe(.carriage_return, {}, 0);
    capture.codepoint(' ');
    capture.observe(.carriage_return, {}, 0);
    capture.finish(0, 0, false);
    const progress = (try channel.receive(listener, &buffer)).?;
    try std.testing.expectEqual(.ambiguous, progress.output_kind);
}
