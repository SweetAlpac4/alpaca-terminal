// Pinned x86-64 Linux ABI. Compile and run before building any Rust code.
#include <ghostty/vt/formatter.h>
#include <stdio.h>
#include <string.h>

#define CHECK(symbol, signature) \
    _Static_assert(_Generic(symbol, signature: 1, default: 0), #symbol)
#define LAYOUT(type, n) \
    _Static_assert(sizeof(type) == (n) && _Alignof(type) == (n), #type)
LAYOUT(GhosttyTerminal, 8);
LAYOUT(GhosttyResult, 4);
LAYOUT(GhosttyTerminalOption, 4);
LAYOUT(GhosttyTerminalData, 4);
LAYOUT(GhosttyTerminalWritePtyFn, 8);
LAYOUT(size_t, 8);
LAYOUT(bool, 1);
CHECK(&ghostty_terminal_new, GhosttyResult (*)(const GhosttyAllocator *, GhosttyTerminal *, uint16_t, uint16_t));
CHECK(&ghostty_terminal_free, void (*)(GhosttyTerminal));
CHECK(&ghostty_terminal_resize, GhosttyResult (*)(GhosttyTerminal, uint16_t, uint16_t, uint32_t, uint32_t));
CHECK(&ghostty_terminal_vt_write, void (*)(GhosttyTerminal, const uint8_t *, size_t));
CHECK(&ghostty_terminal_get, GhosttyResult (*)(GhosttyTerminal, GhosttyTerminalData, void *));
CHECK(&ghostty_terminal_set, GhosttyResult (*)(GhosttyTerminal, GhosttyTerminalOption, const void *));
CHECK((GhosttyTerminalWritePtyFn)0, void (*)(GhosttyTerminal, void *, const uint8_t *, size_t));
LAYOUT(GhosttyFormatter, 8);
LAYOUT(GhosttyWriterFn, 8);
_Static_assert(sizeof(GhosttyWriter) == 16 && _Alignof(GhosttyWriter) == 8, "writer layout");
_Static_assert(offsetof(GhosttyWriter, write) == 0 && offsetof(GhosttyWriter, userdata) == 8, "writer fields");
CHECK((GhosttyWriterFn)0, bool (*)(void *, const uint8_t *, size_t));
CHECK(&ghostty_formatter_format, GhosttyResult (*)(GhosttyFormatter, GhosttyWriter));
CHECK(&ghostty_formatter_format_alloc, GhosttyResult (*)(GhosttyFormatter, const GhosttyAllocator *, uint8_t **, size_t *));
CHECK(&ghostty_formatter_free, void (*)(GhosttyFormatter));
CHECK(&ghostty_free, void (*)(const GhosttyAllocator *, uint8_t *, size_t));
LAYOUT(GhosttyTerminalCompressionMode, 4);
LAYOUT(GhosttyTerminalCompressionResult, 4);
CHECK(&ghostty_terminal_compress, GhosttyResult (*)(GhosttyTerminal, GhosttyTerminalCompressionMode, GhosttyTerminalCompressionResult *));

// A real allocation failure without creating memory pressure.
static void *deny(void *ctx, size_t n, uint8_t align, uintptr_t ra) { return NULL; }
static bool resize(void *ctx, void *p, size_t n, uint8_t align, size_t new_n, uintptr_t ra) { return false; }
static void *remap(void *ctx, void *p, size_t n, uint8_t align, size_t new_n, uintptr_t ra) { return NULL; }
static void release(void *ctx, void *p, size_t n, uint8_t align, uintptr_t ra) {}

struct semantic_probe {
    unsigned count;
    bool valid;
};

static void semantic(GhosttyTerminal term, void *userdata, const GhosttyTerminalSemanticPrompt *event) {
    struct semantic_probe *probe = userdata;
    if (event->size < sizeof(*event)) {
        probe->valid = false;
        return;
    }
    switch (++probe->count) {
    case 1: probe->valid &= event->kind == GHOSTTY_SEMANTIC_PROMPT_PROMPT_START; break;
    case 2: probe->valid &= event->kind == GHOSTTY_SEMANTIC_PROMPT_INPUT_START; break;
    case 3:
        probe->valid &= event->kind == GHOSTTY_SEMANTIC_PROMPT_OUTPUT_START &&
            event->command.len == 7 && memcmp(event->command.ptr, "echo ok", 7) == 0;
        break;
    case 4:
        probe->valid &= event->kind == GHOSTTY_SEMANTIC_PROMPT_COMMAND_END &&
            event->has_exit_code && event->exit_code == 3;
        break;
    case 5:
        probe->valid &= event->kind == GHOSTTY_SEMANTIC_PROMPT_OUTPUT_START &&
            event->command.len == 0;
        break;
    case 6:
        probe->valid &= event->kind == GHOSTTY_SEMANTIC_PROMPT_COMMAND_END &&
            !event->has_exit_code;
        break;
    default: probe->valid = false;
    }
}

static bool metadata_fixture(void) {
    GhosttyTerminal term = NULL;
    if (ghostty_terminal_new(NULL, &term, 80, 24) != GHOSTTY_SUCCESS) return false;
    struct semantic_probe probe = { .valid = true };
    bool ok = ghostty_terminal_set(term, GHOSTTY_TERMINAL_OPT_USERDATA, &probe) == GHOSTTY_SUCCESS &&
        ghostty_terminal_set(term, GHOSTTY_TERMINAL_OPT_SEMANTIC_PROMPT, (const void *)semantic) == GHOSTTY_SUCCESS;
    static const uint8_t transcript[] =
        "\x1b]7;file://localhost/synthetic\a"
        "\x1b]133;A\aprompt\x1b]133;B\aecho ok\r\n"
        "\x1b]133;C;cmdline_url=echo%20ok\aok\r\n\x1b]133;D;3\a"
        "\x1b]133;C\a\x1b]133;D\a";
    if (ok) ghostty_terminal_vt_write(term, transcript, sizeof(transcript) - 1);
    GhosttyString cwd = {0};
    static const char expected[] = "file://localhost/synthetic";
    ok = ok && probe.valid && probe.count == 6 &&
        ghostty_terminal_get(term, GHOSTTY_TERMINAL_DATA_PWD, &cwd) == GHOSTTY_SUCCESS &&
        cwd.len == sizeof(expected) - 1 && memcmp(cwd.ptr, expected, cwd.len) == 0;
    ghostty_terminal_free(term);
    return ok;
}

#define EMIT(key, value) printf("const " #key ": i32 = %d;\n", (int)(value))
int main(void) {
    const GhosttyAllocatorVtable vtable = {
        .alloc = deny, .resize = resize, .remap = remap, .free = release,
    };
    const GhosttyAllocator alloc = {.ctx = NULL, .vtable = &vtable};
    GhosttyTerminal term = NULL;
    GhosttyResult rc = ghostty_terminal_new(&alloc, &term, 80, 24);
    if (rc != GHOSTTY_OUT_OF_MEMORY || term != NULL) return 1;
    if (!metadata_fixture()) return 2;
    EMIT(SUCCESS, GHOSTTY_SUCCESS);
    EMIT(USERDATA, GHOSTTY_TERMINAL_OPT_USERDATA);
    EMIT(WRITE_PTY, GHOSTTY_TERMINAL_OPT_WRITE_PTY);
    EMIT(COLS, GHOSTTY_TERMINAL_DATA_COLS);
    EMIT(ROWS, GHOSTTY_TERMINAL_DATA_ROWS);
    EMIT(CURSOR_X, GHOSTTY_TERMINAL_DATA_CURSOR_X);
    EMIT(CURSOR_Y, GHOSTTY_TERMINAL_DATA_CURSOR_Y);
    EMIT(PROCESSING_ERROR, GHOSTTY_TERMINAL_DATA_VT_PROCESSING_ERROR);
    EMIT(FORMAT_PLAIN, GHOSTTY_FORMATTER_FORMAT_PLAIN);
    EMIT(FORMAT_VT, GHOSTTY_FORMATTER_FORMAT_VT);
    EMIT(FORMAT_HTML, GHOSTTY_FORMATTER_FORMAT_HTML);
    EMIT(IO_ERROR, GHOSTTY_IO_ERROR);
    EMIT(SCROLLBACK_MAX_BYTES, GHOSTTY_TERMINAL_OPT_SCROLLBACK_MAX_BYTES);
    EMIT(COMPRESSION_FULL, GHOSTTY_TERMINAL_COMPRESSION_MODE_FULL);
    EMIT(COMPRESSION_COMPLETE, GHOSTTY_TERMINAL_COMPRESSION_RESULT_COMPLETE);
    return 0;
}
