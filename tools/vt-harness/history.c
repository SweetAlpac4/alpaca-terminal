// Keep by-value Ghostty point and formatter options in C, using the verified
// header. The caller owns the terminal borrow until the formatter is freed.
#include <ghostty/vt/formatter.h>

GhosttyResult alpaca_history_new(GhosttyTerminal terminal,
                                 int32_t emit,
                                 bool unwrap,
                                 GhosttyFormatter *out) {
    *out = NULL;
    size_t rows = 0;
    GhosttyResult rc = ghostty_terminal_get(terminal, GHOSTTY_TERMINAL_DATA_SCROLLBACK_ROWS, &rows);
    if (rc != GHOSTTY_SUCCESS || rows == 0) return rc;
    if (rows - 1 > UINT32_MAX) return GHOSTTY_LIMIT_EXCEEDED;

    uint16_t cols = 0;
    rc = ghostty_terminal_get(terminal, GHOSTTY_TERMINAL_DATA_COLS, &cols);
    if (rc != GHOSTTY_SUCCESS) return rc;
    if (cols == 0) return GHOSTTY_INVALID_VALUE;

    GhosttySelection selection = GHOSTTY_INIT_SIZED(GhosttySelection);
    selection.start = (GhosttyGridRef)GHOSTTY_INIT_SIZED(GhosttyGridRef);
    selection.end = (GhosttyGridRef)GHOSTTY_INIT_SIZED(GhosttyGridRef);
    GhosttyPoint first = {.tag = GHOSTTY_POINT_TAG_HISTORY};
    GhosttyPoint last = {
        .tag = GHOSTTY_POINT_TAG_HISTORY,
        .value.coordinate = {.x = cols - 1, .y = (uint32_t)(rows - 1)},
    };
    rc = ghostty_terminal_grid_ref(terminal, first, &selection.start);
    if (rc != GHOSTTY_SUCCESS) return rc;
    rc = ghostty_terminal_grid_ref(terminal, last, &selection.end);
    if (rc != GHOSTTY_SUCCESS) return rc;

    GhosttyFormatterTerminalOptions options = GHOSTTY_INIT_SIZED(GhosttyFormatterTerminalOptions);
    options.emit = emit;
    options.unwrap = unwrap;
    options.extra = (GhosttyFormatterTerminalExtra)GHOSTTY_INIT_SIZED(GhosttyFormatterTerminalExtra);
    options.extra.screen = (GhosttyFormatterScreenExtra)GHOSTTY_INIT_SIZED(GhosttyFormatterScreenExtra);
    options.selection = &selection;
    return ghostty_formatter_terminal_new(NULL, out, terminal, options);
}
