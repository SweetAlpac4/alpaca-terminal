// Pinned x86-64 Linux ABI. Compile and run before building any Rust code.
#include <ghostty/vt/key.h>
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

LAYOUT(GhosttyKeyEncoder, 8);
LAYOUT(GhosttyKeyEvent, 8);
LAYOUT(GhosttyKeyAction, 4);
LAYOUT(GhosttyKey, 4);
LAYOUT(GhosttyMods, 2);
CHECK(&ghostty_key_encoder_new, GhosttyResult (*)(const GhosttyAllocator *, GhosttyKeyEncoder *));
CHECK(&ghostty_key_encoder_free, void (*)(GhosttyKeyEncoder));
CHECK(&ghostty_key_encoder_setopt_from_terminal, void (*)(GhosttyKeyEncoder, GhosttyTerminal));
CHECK(&ghostty_key_encoder_encode, GhosttyResult (*)(GhosttyKeyEncoder, GhosttyKeyEvent, char *, size_t, size_t *));
CHECK(&ghostty_key_event_new, GhosttyResult (*)(const GhosttyAllocator *, GhosttyKeyEvent *));
CHECK(&ghostty_key_event_free, void (*)(GhosttyKeyEvent));
CHECK(&ghostty_key_event_set_action, void (*)(GhosttyKeyEvent, GhosttyKeyAction));
CHECK(&ghostty_key_event_set_key, void (*)(GhosttyKeyEvent, GhosttyKey));
CHECK(&ghostty_key_event_set_mods, void (*)(GhosttyKeyEvent, GhosttyMods));
CHECK(&ghostty_key_event_set_consumed_mods, void (*)(GhosttyKeyEvent, GhosttyMods));
CHECK(&ghostty_key_event_set_utf8, void (*)(GhosttyKeyEvent, const char *, size_t));
CHECK(&ghostty_key_event_set_composing, void (*)(GhosttyKeyEvent, bool));
CHECK(&ghostty_key_event_set_unshifted_codepoint, void (*)(GhosttyKeyEvent, uint32_t));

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
    EMIT(KEY_A, GHOSTTY_KEY_A);
    EMIT(KEY_C, GHOSTTY_KEY_C);
    EMIT(KEY_UNKNOWN, GHOSTTY_KEY_UNIDENTIFIED);
    EMIT(KEY_UP, GHOSTTY_KEY_ARROW_UP);
    EMIT(ACTION_PRESS, GHOSTTY_KEY_ACTION_PRESS);
    EMIT(ACTION_RELEASE, GHOSTTY_KEY_ACTION_RELEASE);
    EMIT(ACTION_REPEAT, GHOSTTY_KEY_ACTION_REPEAT);
    EMIT(MOD_SHIFT, GHOSTTY_MODS_SHIFT);
    EMIT(MOD_CTRL, GHOSTTY_MODS_CTRL);
    EMIT(OUT_OF_SPACE, GHOSTTY_OUT_OF_SPACE);
    return 0;
}
