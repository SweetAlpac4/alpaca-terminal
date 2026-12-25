//! GTK Recall history and viewer. Manual and passive capture deliver
//! completed records through the same pane-local socket.
const std = @import("std");
const linux = std.os.linux;
const gtk = @import("gtk");
const gdk = @import("gdk");
const glib = @import("glib");
const glibunix = @import("glibunix");
const recall = @import("../../recall.zig");
const i18n = @import("../../os/i18n.zig");
const tr = i18n._;

pub const Session = struct {
    alloc: std.mem.Allocator,
    channel: recall.Channel,
    termio: *@import("../../termio/Termio.zig"),
    automatic: bool = false,
    history: recall.History = .{},
    listener: ?struct { fd: c_int, source: c_uint } = null,
    view: ?View = null,

    const View = struct {
        window: *gtk.Window,
        search: *gtk.SearchEntry,
        status: *gtk.Label,
        results: *gtk.ListBox,
        detail: *gtk.Label,
        preview: *gtk.TextBuffer,
        toggle: *gtk.Button,
        clear: *gtk.Button,
        wrapper_only: *gtk.Button,
        copy_command: *gtk.Button,
        copy_output: *gtk.Button,
        matches: [recall.max_entries]usize = undefined,
        count: usize = 0,
    };

    pub fn destroy(self: *Session) void {
        self.closeView();
        self.disable();
        self.alloc.destroy(self);
    }

    pub fn show(self: *Session, parent: *gtk.Window) void {
        if (self.view) |view| {
            view.window.present();
            return;
        }

        const window: *gtk.Window = .new();
        window.setTitle(tr("Alpaca Recall"));
        window.setTransientFor(parent);
        window.setModal(1);
        window.setDefaultSize(720, 570);

        const content: *gtk.Box = .new(.vertical, 10);
        margins(content.as(gtk.Widget), 16);
        window.setChild(content.as(gtk.Widget));

        const search: *gtk.SearchEntry = .new();
        search.setPlaceholderText(tr("Search commands and output"));
        content.append(search.as(gtk.Widget));

        const status: *gtk.Label = .new(null);
        status.setWrap(1);
        status.setXalign(0);
        status.as(gtk.Widget).addCssClass("dim-label");
        content.append(status.as(gtk.Widget));

        const results: *gtk.ListBox = .new();
        const result_scroll: *gtk.ScrolledWindow = .new();
        result_scroll.setPolicy(.never, .automatic);
        result_scroll.setMinContentHeight(125);
        result_scroll.setHasFrame(1);
        result_scroll.setChild(results.as(gtk.Widget));
        content.append(result_scroll.as(gtk.Widget));

        const detail: *gtk.Label = .new(null);
        detail.setWrap(1);
        detail.setSelectable(1);
        detail.setXalign(0);
        content.append(detail.as(gtk.Widget));

        const output: *gtk.TextView = .new();
        output.setEditable(0);
        output.setCursorVisible(0);
        output.setMonospace(1);
        output.setWrapMode(.char);
        output.setLeftMargin(8);
        output.setRightMargin(8);
        output.setTopMargin(8);
        output.setBottomMargin(8);
        const output_scroll: *gtk.ScrolledWindow = .new();
        output_scroll.as(gtk.Widget).setVexpand(1);
        output_scroll.setHasFrame(1);
        output_scroll.setChild(output.as(gtk.Widget));
        content.append(output_scroll.as(gtk.Widget));

        const controls: *gtk.Box = .new(.horizontal, 8);
        content.append(controls.as(gtk.Widget));
        const toggle = appendButton(controls, tr("Enable Capture"));
        const clear = appendButton(controls, tr("Clear History"));
        const wrapper_only = appendButton(controls, tr("Wrapper Only"));
        const gap: *gtk.Box = .new(.horizontal, 0);
        gap.as(gtk.Widget).setHexpand(1);
        controls.append(gap.as(gtk.Widget));
        const copy_command = appendButton(controls, tr("Copy Command"));
        const copy_output = appendButton(controls, tr("Copy Output"));

        self.view = .{
            .window = window,
            .search = search,
            .status = status,
            .results = results,
            .detail = detail,
            .preview = output.getBuffer(),
            .toggle = toggle,
            .clear = clear,
            .wrapper_only = wrapper_only,
            .copy_command = copy_command,
            .copy_output = copy_output,
        };
        _ = gtk.Window.signals.close_request.connect(window, *Session, closeRequested, self, .{});
        _ = gtk.SearchEntry.signals.search_changed.connect(search, *Session, searchChanged, self, .{});
        const key_controller: *gtk.EventControllerKey = .new();
        key_controller.as(gtk.EventController).setPropagationPhase(.capture);
        _ = gtk.EventControllerKey.signals.key_pressed.connect(key_controller, *Session, keyPressed, self, .{});
        window.as(gtk.Widget).addController(key_controller.as(gtk.EventController));
        _ = gtk.ListBox.signals.row_selected.connect(results, *Session, rowSelected, self, .{});
        _ = gtk.Button.signals.clicked.connect(toggle, *Session, toggleCapture, self, .{});
        _ = gtk.Button.signals.clicked.connect(clear, *Session, clearHistory, self, .{});
        _ = gtk.Button.signals.clicked.connect(wrapper_only, *Session, enableWrapper, self, .{});
        _ = gtk.Button.signals.clicked.connect(copy_command, *Session, copy, self, .{});
        _ = gtk.Button.signals.clicked.connect(copy_output, *Session, copy, self, .{});
        self.refresh();
        window.setFocus(search.as(gtk.Widget));
        window.present();
    }

    fn margins(widget: *gtk.Widget, size: c_int) void {
        widget.setMarginTop(size);
        widget.setMarginBottom(size);
        widget.setMarginStart(size);
        widget.setMarginEnd(size);
    }

    fn appendButton(box: *gtk.Box, label: [*:0]const u8) *gtk.Button {
        const button: *gtk.Button = .newWithLabel(label);
        box.append(button.as(gtk.Widget));
        return button;
    }

    fn closeRequested(_: *gtk.Window, self: *Session) callconv(.c) c_int {
        self.closeView();
        return 1;
    }

    fn keyPressed(
        _: *gtk.EventControllerKey,
        keyval: c_uint,
        _: c_uint,
        _: gdk.ModifierType,
        self: *Session,
    ) callconv(.c) c_int {
        if (keyval != gdk.KEY_Escape) return 0;
        self.closeView();
        return 1;
    }

    fn closeView(self: *Session) void {
        const view = self.view orelse return;
        self.view = null;
        view.window.destroy();
    }

    fn enable(self: *Session, automatic: bool) void {
        const fd = self.channel.listen() catch {
            if (self.view) |view| view.status.setText(tr("Could not open this pane’s capture channel."));
            return;
        };
        if (automatic) self.termio.setRecallCapture(self.channel) catch {
            _ = linux.close(fd);
            if (self.view) |view| view.status.setText(tr("Could not start automatic capture."));
            return;
        };
        self.automatic = automatic;
        // This source sleeps until a complete record is published.
        const source = glibunix.fdAdd(fd, .{ .in = true }, socketReady, self);
        self.listener = .{ .fd = fd, .source = source };
        self.refresh();
    }

    fn disable(self: *Session) void {
        if (self.automatic) {
            self.termio.setRecallCapture(null) catch unreachable;
            self.automatic = false;
        }
        if (self.listener) |listener| {
            _ = glib.Source.remove(listener.source);
            _ = linux.close(listener.fd);
            self.listener = null;
        }
        self.history.clear(self.alloc);
    }

    fn toggleCapture(_: *gtk.Button, self: *Session) callconv(.c) void {
        if (self.listener == null) {
            self.enable(self.termio.recallSupported());
        } else {
            self.disable();
            self.refresh();
        }
    }

    fn enableWrapper(_: *gtk.Button, self: *Session) callconv(.c) void {
        if (self.listener == null) self.enable(false);
    }

    fn clearHistory(_: *gtk.Button, self: *Session) callconv(.c) void {
        const automatic = self.automatic;
        self.disable();
        self.refresh();
        self.enable(automatic);
    }

    fn socketReady(fd: c_int, _: glib.IOCondition, data: ?*anyopaque) callconv(.c) c_int {
        const self: *Session = @ptrCast(@alignCast(data.?));
        var buffer: [recall.max_packet]u8 = undefined;
        var changed = false;
        // Limit the work of a single GTK dispatch even if the socket fills.
        for (0..8) |_| {
            const record = self.channel.receive(fd, &buffer) catch |err| switch (err) {
                error.InvalidRecord => continue,
                else => {
                    self.disable();
                    self.refresh();
                    return 0;
                },
            } orelse break;
            self.history.add(self.alloc, record) catch continue;
            changed = true;
        }
        if (changed) self.refresh();
        return 1;
    }

    fn searchChanged(_: *gtk.SearchEntry, self: *Session) callconv(.c) void {
        self.refresh();
    }

    fn refresh(self: *Session) void {
        const view = if (self.view) |*v| v else return;
        const enabled = self.listener != null;
        const supported = self.termio.recallSupported();
        view.toggle.setLabel(if (enabled)
            tr("Disable and Clear")
        else if (supported)
            tr("Enable Automatic")
        else
            tr("Enable Wrapper"));
        view.wrapper_only.as(gtk.Widget).setVisible(@intFromBool(!enabled and supported));
        view.clear.as(gtk.Widget).setSensitive(@intFromBool(enabled));
        view.count = 0;
        view.results.removeAll();
        const query = std.mem.span(view.search.as(gtk.Editable).getText());
        const folded = if (query.len <= recall.max_output) glib.utf8Casefold(query, @intCast(query.len)) else null;
        defer if (folded) |f| glib.free(f);
        if (folded) |f| {
            for (0..self.history.count) |i| {
                const record = self.history.newest(i);
                const needle = std.mem.span(f);
                if (needle.len != 0 and
                    !matches(record.command, needle) and !matches(record.output, needle)) continue;

                const title = self.alloc.dupeSentinel(u8, record.command, 0) catch continue;
                defer self.alloc.free(title);
                const label: *gtk.Label = .new(title);
                label.setXalign(0);
                label.setSingleLineMode(1);
                label.setEllipsize(.end);
                label.setMaxWidthChars(75);
                margins(label.as(gtk.Widget), 6);
                view.matches[view.count] = i;
                view.count += 1;
                view.results.append(label.as(gtk.Widget));
            }
        }

        view.status.setText(if (!enabled and supported)
            tr("Capture off. Integrated Zsh supports automatic capture. Enable it only for non-sensitive work.")
        else if (!enabled)
            tr("Capture off. Automatic capture requires a directly integrated Zsh prompt.")
        else if (self.automatic)
            tr("Automatic capture on. PTY output can include text from other processes.")
        else
            tr("Wrapper capture on. Run alpaca-recall COMMAND in integrated Zsh."));
        view.results.selectRow(view.results.getRowAtIndex(0));
        self.showRecord(view.results.getSelectedRow());
    }

    fn matches(text: []const u8, folded_query: []const u8) bool {
        if (text.len == 0) return false;
        var buffer: [recall.max_output + 1]u8 = undefined;
        @memcpy(buffer[0..text.len], text);
        buffer[text.len] = 0;
        const folded = glib.utf8Casefold(buffer[0..text.len :0], @intCast(text.len));
        defer glib.free(folded);
        return std.mem.indexOf(u8, std.mem.span(folded), folded_query) != null;
    }

    fn rowSelected(_: *gtk.ListBox, row: ?*gtk.ListBoxRow, self: *Session) callconv(.c) void {
        self.showRecord(row);
    }

    fn selected(self: *const Session, view: *const View, row: ?*gtk.ListBoxRow) ?recall.Record {
        const index = (row orelse return null).getIndex();
        if (index < 0 or index >= view.count) return null;
        return self.history.newest(view.matches[@intCast(index)]);
    }

    fn showRecord(self: *Session, row: ?*gtk.ListBoxRow) void {
        const view = if (self.view) |*v| v else return;
        const record = self.selected(view, row);
        view.copy_command.as(gtk.Widget).setSensitive(@intFromBool(record != null));
        view.copy_output.as(gtk.Widget).setSensitive(@intFromBool(
            if (record) |r| r.output_kind == .text and r.output.len > 0 else false,
        ));
        view.detail.setText("");
        view.preview.setText("", 0);
        const r = record orelse return;

        const date = glib.DateTime.newFromUnixLocal(r.started);
        defer if (date) |d| d.unref();
        const date_text = if (date) |d| d.format("%Y-%m-%d %H:%M:%S %Z") else null;
        defer if (date_text) |d| glib.free(d);
        const metadata = std.fmt.allocPrintSentinel(self.alloc, "{s}   ·   {s} {d}   ·   {s}\n{s}", .{
            date_text orelse tr("Time unavailable"),
            tr("Exit"),
            r.exit_code,
            if (r.automatic) tr("Observed PTY output · attribution unverified") else tr("Explicit wrapper"),
            if (r.cwd.len > 0) r.cwd else std.mem.span(tr("Working directory unavailable")),
        }, 0) catch return;
        defer self.alloc.free(metadata);
        view.detail.setText(metadata);

        const text = switch (r.output_kind) {
            .text => if (r.output.len == 0) tr("No output") else blk: {
                const output = self.alloc.dupeSentinel(u8, r.output, 0) catch return;
                defer self.alloc.free(output);
                view.preview.setText(output, @intCast(output.len));
                break :blk null;
            },
            .too_large => tr("Output unavailable. It exceeded 16 KiB."),
            .non_text => tr("Output unavailable. It contained terminal controls or non-text bytes."),
            .open_pipe => tr("Output unavailable. A descendant kept the output pipe open."),
            .ambiguous => tr("Output unavailable. Input, background jobs, or terminal controls made attribution ambiguous."),
        };
        if (text) |t| view.preview.setText(t, -1);
    }

    fn copy(button: *gtk.Button, self: *Session) callconv(.c) void {
        const view = if (self.view) |*v| v else return;
        const record = self.selected(view, view.results.getSelectedRow()) orelse return;
        const text = if (button == view.copy_command) record.command else record.output;
        if (text.len == 0) return;
        const copy_text = self.alloc.dupeSentinel(u8, text, 0) catch return;
        defer self.alloc.free(copy_text);
        view.window.as(gtk.Widget).getClipboard().setText(copy_text);
    }
};
