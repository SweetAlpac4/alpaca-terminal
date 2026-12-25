//! The Linux Recall helper runs before GUI initialization and forks while
//! single-threaded. The child sees a private pipe and has no controlling TTY.
const std = @import("std");
const linux = std.os.linux;
const posix = std.posix;
const recall = @import("recall.zig");
const io = std.Io.Threaded.global_single_threaded.io();

extern "c" fn execvp(file: [*:0]const u8, argv: [*:null]const ?[*:0]const u8) c_int;
extern "c" fn unsetenv(name: [*:0]const u8) c_int;
extern "c" fn tcgetpgrp(fd: linux.fd_t) linux.pid_t;

pub const flag = "--alpaca-recall-run";

pub fn maybeRun(init: std.process.Init.Minimal) void {
    var args = init.args.iterate();
    _ = args.next();
    const first = args.next() orelse return;
    if (!std.mem.eql(u8, first, flag)) return;

    std.process.exit(run(init) catch |err| {
        message(switch (err) {
            error.Disabled => "Alpaca Recall: enable capture in this pane first.\n",
            error.NotForeground => "Alpaca Recall: run in the foreground without output redirection.\n",
            error.CommandTooLong => "Alpaca Recall: command text exceeds 2 KiB.\n",
            error.InvalidCommand => "Alpaca Recall: pass an external command and text arguments.\n",
            else => "Alpaca Recall: could not complete capture.\n",
        });
        std.process.exit(125);
    });
}

fn message(text: []const u8) void {
    std.Io.File.stderr().writeStreamingAll(io, text) catch {};
}

fn run(init: std.process.Init.Minimal) !u8 {
    const key = init.environ.getPosix(recall.env_key) orelse return error.Disabled;
    const channel = recall.Channel.parse(key) catch return error.Disabled;
    if (tcgetpgrp(1) != @as(linux.pid_t, @intCast(try recall.syscall(linux.getpgid(0))))) return error.NotForeground;
    const socket = channel.connect() catch return error.Disabled;
    defer _ = linux.close(socket);

    var arena = std.heap.ArenaAllocator.init(std.heap.page_allocator);
    defer arena.deinit();
    const alloc = arena.allocator();
    const args = (try init.args.toSlice(alloc))[2..];
    if (args.len == 0 or args[0].len == 0) return error.InvalidCommand;
    var command_buffer: [recall.max_command]u8 = undefined;
    const command = try commandText(args, &command_buffer);
    const argv = try alloc.allocSentinel(?[*:0]const u8, args.len, null);
    for (args, argv) |arg, *ptr| ptr.* = arg.ptr;
    // Never pass the pane capability through exec to the command.
    if (unsetenv(recall.env_key) != 0) return error.SystemCallFailed;

    var cwd_buffer: [recall.max_cwd]u8 = undefined;
    const cwd = cwd: {
        const len = recall.syscall(linux.getcwd(&cwd_buffer, cwd_buffer.len)) catch break :cwd "";
        const path = cwd_buffer[0 .. len - 1 :0];
        break :cwd if (recall.Record.isText(path)) path else "";
    };
    const started = std.Io.Timestamp.now(io, .real).toSeconds();
    var pipe: [2]linux.fd_t = undefined;
    var launch: [2]linux.fd_t = undefined;
    const pid: linux.pid_t = spawn: {
        _ = try recall.syscall(linux.pipe2(&pipe, .{ .CLOEXEC = true }));
        errdefer for (pipe) |fd| {
            _ = linux.close(fd);
        };
        _ = try recall.syscall(linux.pipe2(&launch, .{ .CLOEXEC = true }));
        errdefer for (launch) |fd| {
            _ = linux.close(fd);
        };
        const flags: linux.O = .{ .NONBLOCK = true };
        _ = try recall.syscall(linux.fcntl(pipe[0], linux.F.SETFL, @as(u32, @bitCast(flags))));

        const parent = linux.getpid();
        const child: linux.pid_t = @intCast(try recall.syscall(linux.fork()));
        if (child == 0) execChild(parent, pipe[1], launch[1], argv);
        _ = linux.close(pipe[1]);
        _ = linux.close(launch[1]);
        break :spawn child;
    };
    defer _ = linux.close(pipe[0]);
    defer _ = linux.close(launch[0]);

    signal_child.store(pid, .monotonic);
    const action: posix.Sigaction = .{
        .handler = .{ .handler = forwardSignal },
        .mask = posix.sigemptyset(),
        .flags = 0,
    };
    for ([_]linux.SIG{ .HUP, .INT, .QUIT, .TERM }) |sig| posix.sigaction(sig, &action, null);
    var status: u32 = 0;
    var reaped = false;
    defer if (!reaped) {
        _ = linux.kill(-pid, .KILL);
        _ = linux.kill(pid, .KILL);
        signal_child.store(0, .monotonic);
        waitChild(pid, &status) catch {};
    };

    if (try launchError(launch[0])) |code| {
        signal_child.store(0, .monotonic);
        try waitChild(pid, &status);
        reaped = true;
        message(if (code == 127)
            "Alpaca Recall: unable to execute command.\n"
        else
            "Alpaca Recall: could not prepare the command.\n");
        return code;
    }

    const pidfd: linux.fd_t = @intCast(try recall.syscall(linux.pidfd_open(pid, 0)));
    defer _ = linux.close(pidfd);
    var output: [recall.max_output]u8 = undefined;
    var result = try collect(pipe[0], pidfd, &output);
    signal_child.store(0, .monotonic);
    try waitChild(pid, &status);
    reaped = true;
    if (!linux.W.IFEXITED(status)) return 128 + @as(u8, @intCast(@backingInt(linux.W.TERMSIG(status))));

    const exit_code = linux.W.EXITSTATUS(status);
    if (result.kind == .text and !recall.Record.isText(result.bytes)) result.kind = .non_text;
    channel.send(socket, .{
        .command = command,
        .cwd = cwd,
        .started = started,
        .exit_code = exit_code,
        .output_kind = result.kind,
        .output = if (result.kind == .text) result.bytes else "",
    }) catch message("Alpaca Recall: this execution was not saved.\n");
    return exit_code;
}

fn execChild(
    parent: linux.pid_t,
    output: linux.fd_t,
    launch: linux.fd_t,
    argv: [:null]const ?[*:0]const u8,
) noreturn {
    if (linux.errno(linux.prctl(@backingInt(linux.PR.SET_PDEATHSIG), @backingInt(linux.SIG.KILL), 0, 0, 0)) != .SUCCESS or
        linux.getppid() != parent or
        linux.errno(linux.setsid()) != .SUCCESS) launchFailed(launch, 125);
    const input = std.c.open("/dev/null", .{ .CLOEXEC = true });
    if (input < 0 or std.c.dup2(input, 0) < 0 or
        std.c.dup2(output, 1) < 0 or std.c.dup2(output, 2) < 0) launchFailed(launch, 125);
    _ = execvp(argv[0].?, argv.ptr);
    launchFailed(launch, 127);
}

fn launchFailed(fd: linux.fd_t, code: u8) noreturn {
    const status = [1]u8{code};
    _ = linux.write(fd, &status, status.len);
    linux.exit_group(code);
}

fn launchError(fd: linux.fd_t) !?u8 {
    var status: [1]u8 = undefined;
    while (true) {
        const rc = linux.read(fd, &status, status.len);
        if (linux.errno(rc) == .INTR) continue;
        // The kernel closes the last writer when exec succeeds.
        return if (try recall.syscall(rc) == 0) null else status[0];
    }
}

var signal_child: std.atomic.Value(linux.pid_t) = .init(0);

fn forwardSignal(sig: linux.SIG) callconv(.c) void {
    const pid = signal_child.load(.monotonic);
    if (pid > 0) _ = linux.kill(-pid, sig);
    linux.exit_group(128 + @as(i32, @intCast(@backingInt(sig))));
}

fn waitChild(pid: linux.pid_t, status: *u32) !void {
    while (true) {
        const rc = linux.waitpid(pid, @ptrCast(status), 0);
        if (linux.errno(rc) == .INTR) continue;
        _ = try recall.syscall(rc);
        return;
    }
}

fn commandText(args: []const [:0]const u8, buffer: *[recall.max_command]u8) ![]const u8 {
    var writer: std.Io.Writer = .fixed(buffer);
    for (args, 0..) |arg, i| {
        if (!recall.Record.isText(arg)) return error.InvalidCommand;
        if (i != 0) writer.writeByte(' ') catch return error.CommandTooLong;
        writer.writeByte('\'') catch return error.CommandTooLong;
        var parts = std.mem.splitScalar(u8, arg, '\'');
        writer.writeAll(parts.first()) catch return error.CommandTooLong;
        while (parts.next()) |part| {
            writer.writeAll("'\\''") catch return error.CommandTooLong;
            writer.writeAll(part) catch return error.CommandTooLong;
        }
        writer.writeByte('\'') catch return error.CommandTooLong;
    }
    return writer.buffered();
}

const Capture = struct { kind: recall.Output = .text, bytes: []const u8 };

fn collect(pipe: linux.fd_t, pidfd: linux.fd_t, output: *[recall.max_output]u8) !Capture {
    var result: Capture = .{ .bytes = output[0..0] };
    var fds = [_]linux.pollfd{
        .{ .fd = pipe, .events = linux.POLL.IN, .revents = 0 },
        .{ .fd = pidfd, .events = linux.POLL.IN, .revents = 0 },
    };
    var buffer: [8192]u8 = undefined;
    var after_exit: usize = 0;
    while (true) {
        const poll_result = linux.poll(&fds, fds.len, -1);
        if (linux.errno(poll_result) == .INTR) continue;
        _ = try recall.syscall(poll_result);
        const exited = fds[1].revents & linux.POLL.IN != 0;
        const read_result = linux.read(pipe, &buffer, buffer.len);
        switch (linux.errno(read_result)) {
            .INTR => continue,
            .AGAIN => if (exited) return .{ .kind = .open_pipe, .bytes = "" } else continue,
            else => {},
        }

        const size = try recall.syscall(read_result);
        if (size == 0) return result;
        if (exited) {
            // A descendant may keep the pipe open and continuously write
            // after the command exits. Bound how much we'll drain.
            after_exit += size;
            if (after_exit > 1024 * 1024) return .{ .kind = .open_pipe, .bytes = "" };
        }
        try std.Io.File.stdout().writeStreamingAll(io, buffer[0..size]);
        if (result.kind == .text) {
            const end = result.bytes.len + size;
            if (end <= output.len) {
                @memcpy(output[result.bytes.len..end], buffer[0..size]);
                result.bytes = output[0..end];
            } else {
                result = .{ .kind = .too_large, .bytes = "" };
            }
        }
    }
}

test "command text preserves literal argument boundaries" {
    var buffer: [recall.max_command]u8 = undefined;
    try std.testing.expectEqualStrings(
        "'echo' 'it'\\''s' '' 'λ x'",
        try commandText(&.{ "echo", "it's", "", "λ x" }, &buffer),
    );
}

test "helper refuses to run without its pane channel" {
    try std.testing.expectError(error.Disabled, run(.{ .args = undefined, .environ = .empty }));
}
