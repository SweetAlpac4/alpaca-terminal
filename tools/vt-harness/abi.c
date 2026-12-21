// Pinned x86-64 Linux ABI. Compile and run before building any Rust code.
#include <ghostty/vt/terminal.h>
#include <stdio.h>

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

// A real allocation failure without creating memory pressure.
static void *deny(void *ctx, size_t n, uint8_t align, uintptr_t ra) { return NULL; }
static bool resize(void *ctx, void *p, size_t n, uint8_t align, size_t new_n, uintptr_t ra) { return false; }
static void *remap(void *ctx, void *p, size_t n, uint8_t align, size_t new_n, uintptr_t ra) { return NULL; }
static void release(void *ctx, void *p, size_t n, uint8_t align, uintptr_t ra) {}

#define EMIT(key, value) printf("const " #key ": i32 = %d;\n", (int)(value))
int main(void) {
    const GhosttyAllocatorVtable vtable = {
        .alloc = deny, .resize = resize, .remap = remap, .free = release,
    };
    const GhosttyAllocator alloc = {.ctx = NULL, .vtable = &vtable};
    GhosttyTerminal term = NULL;
    GhosttyResult rc = ghostty_terminal_new(&alloc, &term, 80, 24);
    if (rc != GHOSTTY_OUT_OF_MEMORY || term != NULL) return 1;
    EMIT(SUCCESS, GHOSTTY_SUCCESS);
    EMIT(USERDATA, GHOSTTY_TERMINAL_OPT_USERDATA);
    EMIT(WRITE_PTY, GHOSTTY_TERMINAL_OPT_WRITE_PTY);
    EMIT(COLS, GHOSTTY_TERMINAL_DATA_COLS);
    EMIT(ROWS, GHOSTTY_TERMINAL_DATA_ROWS);
    EMIT(CURSOR_X, GHOSTTY_TERMINAL_DATA_CURSOR_X);
    EMIT(CURSOR_Y, GHOSTTY_TERMINAL_DATA_CURSOR_Y);
    EMIT(PROCESSING_ERROR, GHOSTTY_TERMINAL_DATA_VT_PROCESSING_ERROR);
    return 0;
}
