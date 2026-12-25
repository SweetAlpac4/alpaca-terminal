//! Linux Recall transport and bounded, pane-local history. Each datagram
//! carries one completed execution and identifies its capture source.
const std = @import("std");
const linux = std.os.linux;
const Allocator = std.mem.Allocator;

pub const env_key = "ALPACA_RECALL_CHANNEL";
pub const marker_env_key = "ALPACA_RECALL_AUTO";
pub const Marker = [32]u8;

pub fn newMarker(io: std.Io) !Marker {
    var bytes: [16]u8 = undefined;
    try io.randomSecure(&bytes);
    return std.fmt.bytesToHex(bytes, .lower);
}
pub const max_entries = 32;
pub const max_command = 2048;
pub const max_cwd = 4096;
pub const max_output = 16 * 1024;
const header_len = 32;
pub const max_packet = header_len + max_command + max_cwd + max_output;

pub const Channel = struct {
    // The socket name is visible in /proc/net/unix. The second half is a
    // separate per-pane capability and never appears in the socket name.
    bytes: [32]u8,

    pub fn init(io: std.Io) !Channel {
        var result: Channel = undefined;
        try io.randomSecure(&result.bytes);
        return result;
    }

    pub fn text(self: Channel) [64]u8 {
        return std.fmt.bytesToHex(self.bytes, .lower);
    }

    pub fn parse(value: []const u8) !Channel {
        var result: Channel = undefined;
        if (value.len != 64) return error.InvalidChannel;
        _ = try std.fmt.hexToBytes(&result.bytes, value);
        return result;
    }

    fn socket(self: Channel, receiver: bool) !linux.fd_t {
        const fd: linux.fd_t = @intCast(try syscall(linux.socket(
            linux.AF.UNIX,
            linux.SOCK.DGRAM | linux.SOCK.CLOEXEC | linux.SOCK.NONBLOCK,
            0,
        )));
        errdefer _ = linux.close(fd);
        var address: linux.sockaddr.un = .{ .path = @splat(0) };
        const name = "alpaca-recall-" ++ std.fmt.bytesToHex(self.bytes[0..16].*, .lower);
        @memcpy(address.path[1..][0..name.len], name);
        const len = @offsetOf(linux.sockaddr.un, "path") + 1 + name.len;
        _ = try syscall(if (receiver)
            linux.bind(fd, @ptrCast(&address), len)
        else
            linux.connect(fd, &address, len));
        return fd;
    }

    pub fn listen(self: Channel) !linux.fd_t {
        return self.socket(true);
    }

    pub fn connect(self: Channel) !linux.fd_t {
        return self.socket(false);
    }

    pub fn send(self: Channel, fd: linux.fd_t, record: Record) !void {
        var packet: [max_packet]u8 = undefined;
        const encoded = try record.encode(self, &packet);
        const sent = try syscall(linux.sendto(fd, encoded.ptr, encoded.len, linux.MSG.NOSIGNAL, null, 0));
        if (sent != encoded.len) return error.ShortSend;
    }

    pub fn receive(self: Channel, fd: linux.fd_t, buffer: *[max_packet]u8) !?Record {
        const rc = linux.recvfrom(fd, buffer, buffer.len, linux.MSG.TRUNC, null, null);
        if (linux.errno(rc) == .AGAIN) return null;
        const size = try syscall(rc);
        if (size > buffer.len) return error.InvalidRecord;
        return try Record.decode(self, buffer[0..size]);
    }
};

pub fn syscall(result: usize) !usize {
    return if (linux.errno(result) == .SUCCESS) result else error.SystemCallFailed;
}

pub const Output = enum(u8) { text, too_large, non_text, open_pipe, ambiguous };

pub const Record = struct {
    started: i64,
    exit_code: u8,
    command: []const u8,
    cwd: []const u8,
    output: []const u8 = "",
    output_kind: Output = .text,
    automatic: bool = false,

    pub fn isText(bytes: []const u8) bool {
        if (!std.unicode.utf8ValidateSlice(bytes)) return false;
        var view = (std.unicode.Utf8View.initUnchecked(bytes)).iterator();
        while (view.nextCodepoint()) |cp| {
            switch (cp) {
                '\t', '\n' => {},
                0...8, 11...31, 127...159 => return false,
                else => {},
            }
        }
        return true;
    }

    fn valid(self: Record) bool {
        return self.command.len > 0 and self.command.len <= max_command and
            self.cwd.len <= max_cwd and self.output.len <= max_output and
            isText(self.command) and isText(self.cwd) and isText(self.output) and
            (self.output_kind == .text or self.output.len == 0);
    }

    fn encode(self: Record, channel: Channel, packet: *[max_packet]u8) ![]const u8 {
        if (!self.valid()) return error.InvalidRecord;
        @memcpy(packet[0..16], channel.bytes[16..32]);
        packet[16] = 1;
        packet[17] = self.exit_code;
        packet[18] = @backingInt(self.output_kind);
        packet[19] = @intFromBool(self.automatic);
        std.mem.writeInt(i64, packet[20..28], self.started, .little);
        std.mem.writeInt(u16, packet[28..30], @intCast(self.command.len), .little);
        std.mem.writeInt(u16, packet[30..32], @intCast(self.cwd.len), .little);
        const command_end = header_len + self.command.len;
        const cwd_end = command_end + self.cwd.len;
        @memcpy(packet[header_len..command_end], self.command);
        @memcpy(packet[command_end..cwd_end], self.cwd);
        @memcpy(packet[cwd_end..][0..self.output.len], self.output);
        return packet[0 .. cwd_end + self.output.len];
    }

    fn decode(channel: Channel, packet: []const u8) !Record {
        if (packet.len < header_len or packet[16] != 1 or packet[19] > 1 or
            !std.crypto.timing_safe.eql([16]u8, packet[0..16].*, channel.bytes[16..32].*))
            return error.InvalidRecord;
        const command_end = header_len + @as(usize, std.mem.readInt(u16, packet[28..30], .little));
        const cwd_end = command_end + std.mem.readInt(u16, packet[30..32], .little);
        if (cwd_end > packet.len) return error.InvalidRecord;
        const record: Record = .{
            .command = packet[header_len..command_end],
            .cwd = packet[command_end..cwd_end],
            .output = packet[cwd_end..],
            .started = std.mem.readInt(i64, packet[20..28], .little),
            .exit_code = packet[17],
            .output_kind = std.enums.fromInt(Output, packet[18]) orelse return error.InvalidRecord,
            .automatic = packet[19] == 1,
        };
        if (!record.valid()) return error.InvalidRecord;
        return record;
    }
};

pub const History = struct {
    const Entry = struct { record: Record, bytes: []u8 };
    entries: [max_entries]Entry = undefined,
    next: usize = 0,
    count: usize = 0,

    pub fn add(self: *History, alloc: Allocator, record: Record) !void {
        const bytes = try std.mem.concat(alloc, u8, &.{ record.command, record.cwd, record.output });
        if (self.count == max_entries) alloc.free(self.entries[self.next].bytes);
        const cwd_end = record.command.len + record.cwd.len;
        var owned = record;
        owned.command = bytes[0..record.command.len];
        owned.cwd = bytes[record.command.len..cwd_end];
        owned.output = bytes[cwd_end..];
        self.entries[self.next] = .{ .record = owned, .bytes = bytes };
        self.next = (self.next + 1) % max_entries;
        self.count = @min(self.count + 1, max_entries);
    }

    pub fn newest(self: *const History, index: usize) Record {
        std.debug.assert(index < self.count);
        return self.entries[(self.next + max_entries - 1 - index) % max_entries].record;
    }

    pub fn clear(self: *History, alloc: Allocator) void {
        for (0..self.count) |i| alloc.free(self.entries[i].bytes);
        self.* = .{};
    }
};

test "valid packets preserve independent records, empty output and Unicode" {
    const channel: Channel = .{ .bytes = @splat(9) };
    const alloc = std.testing.allocator;
    var history: History = .{};
    defer history.clear(alloc);
    var buffer: [max_packet]u8 = undefined;
    const example: Record = .{
        .command = "'cargo' 'build'",
        .cwd = "/tmp/雪",
        .output = "error: λ\nsecond line\n",
        .started = 100,
        .exit_code = 101,
    };
    for (0..max_entries + 2) |i| {
        var record = example;
        if (i != 2) {
            record.command = "'true'";
            record.exit_code = 0;
            record.output = "";
        }
        try history.add(alloc, try Record.decode(channel, try record.encode(channel, &buffer)));
    }
    try std.testing.expectEqual(max_entries, history.count);
    try std.testing.expectEqualStrings("", history.newest(0).output);
    try std.testing.expectEqualStrings(example.command, history.newest(max_entries - 1).command);
    try std.testing.expectEqualStrings(example.output, history.newest(max_entries - 1).output);
    try std.testing.expectEqualStrings(example.cwd, history.newest(max_entries - 1).cwd);
    try std.testing.expectEqual(101, history.newest(max_entries - 1).exit_code);
}

test "partial, foreign, control and over-limit records fail closed" {
    const channel: Channel = .{ .bytes = @splat(8) };
    const foreign: Channel = .{ .bytes = @splat(7) };
    var buf: [max_packet]u8 = undefined;
    var record: Record = .{ .command = "build", .started = 2, .exit_code = 1, .cwd = "" };
    const packet = try record.encode(channel, &buf);
    try std.testing.expectError(error.InvalidRecord, Record.decode(foreign, packet));
    try std.testing.expectError(error.InvalidRecord, Record.decode(channel, packet[0..header_len]));
    record.output = "\x1b[?1049hsecret";
    try std.testing.expectError(error.InvalidRecord, record.encode(channel, &buf));
    record.output = &(@as([max_output + 1]u8, @splat('a')));
    try std.testing.expectError(error.InvalidRecord, record.encode(channel, &buf));
}

test "clear or disable invalidates senders connected to the old listener" {
    const channel = try Channel.init(std.testing.io);
    const old_listener = try channel.listen();
    const sender = channel.connect() catch |err| {
        _ = linux.close(old_listener);
        return err;
    };
    defer _ = linux.close(sender);
    _ = linux.close(old_listener);

    const new_listener = try channel.listen();
    defer _ = linux.close(new_listener);
    const entry: Record = .{ .command = "true", .cwd = "/", .exit_code = 0, .started = 10 };
    try std.testing.expectError(error.SystemCallFailed, channel.send(sender, entry));
    var packet: [max_packet]u8 = undefined;
    try std.testing.expectEqual(null, try channel.receive(new_listener, &packet));

    const new_sender = try channel.connect();
    defer _ = linux.close(new_sender);
    try channel.send(new_sender, entry);
    try std.testing.expectEqualStrings(entry.command, (try channel.receive(new_listener, &packet)).?.command);
}
