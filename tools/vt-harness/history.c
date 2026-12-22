// Keep by-value Ghostty point and formatter options in C, using the verified
// header. The caller owns the terminal borrow until the formatter is freed.
#include <ghostty/vt/formatter.h>

// Diagnostic for this pinned SDK only. Compare opaque node identities within
// one terminal borrow. The caller receives a row boundary, never a node.
GhosttyResult alpaca_history_page_end(GhosttyTerminal terminal, uint32_t first, uint32_t *end) {
    size_t rows = 0;
    GhosttyResult rc = ghostty_terminal_get(terminal, GHOSTTY_TERMINAL_DATA_SCROLLBACK_ROWS, &rows);
    if (rc != GHOSTTY_SUCCESS) return rc;
    if (rows > UINT32_MAX) return GHOSTTY_LIMIT_EXCEEDED;
    if (first >= rows) {
        *end = first;
        return GHOSTTY_SUCCESS;
    }

    GhosttyGridRef start = GHOSTTY_INIT_SIZED(GhosttyGridRef);
    GhosttyPoint point = {
        .tag = GHOSTTY_POINT_TAG_HISTORY,
        .value.coordinate = {.y = first},
    };
    rc = ghostty_terminal_grid_ref(terminal, point, &start);
    if (rc != GHOSTTY_SUCCESS) return rc;
    uint32_t lo = first + 1;
    uint32_t hi = (uint32_t)rows;
    while (lo < hi) {
        uint32_t mid = lo + (hi - lo) / 2;
        GhosttyGridRef ref = GHOSTTY_INIT_SIZED(GhosttyGridRef);
        point.value.coordinate.y = mid;
        rc = ghostty_terminal_grid_ref(terminal, point, &ref);
        if (rc != GHOSTTY_SUCCESS) return rc;
        if (ref.node == start.node) lo = mid + 1;
        else hi = mid;
    }
    *end = lo;
    return GHOSTTY_SUCCESS;
}

GhosttyResult alpaca_history_new(GhosttyTerminal terminal,
                                 int32_t emit,
                                 bool unwrap,
                                 uint32_t first_row,
                                 uint32_t row_limit,
                                 GhosttyFormatter *out) {
    *out = NULL;
    size_t rows = 0;
    GhosttyResult rc = ghostty_terminal_get(terminal, GHOSTTY_TERMINAL_DATA_SCROLLBACK_ROWS, &rows);
    if (rc != GHOSTTY_SUCCESS || first_row >= rows) return rc;
    // Zero requests the whole remaining history. A nonzero limit selects
    // physical rows, which can split wrapped lines and formatter state.
    if (row_limit != 0 && row_limit < rows - first_row) {
        rows = (size_t)first_row + row_limit;
    }
    if (rows - 1 > UINT32_MAX) return GHOSTTY_LIMIT_EXCEEDED;

    uint16_t cols = 0;
    rc = ghostty_terminal_get(terminal, GHOSTTY_TERMINAL_DATA_COLS, &cols);
    if (rc != GHOSTTY_SUCCESS) return rc;
    if (cols == 0) return GHOSTTY_INVALID_VALUE;

    GhosttySelection selection = GHOSTTY_INIT_SIZED(GhosttySelection);
    selection.start = (GhosttyGridRef)GHOSTTY_INIT_SIZED(GhosttyGridRef);
    selection.end = (GhosttyGridRef)GHOSTTY_INIT_SIZED(GhosttyGridRef);
    GhosttyPoint first = {
        .tag = GHOSTTY_POINT_TAG_HISTORY,
        .value.coordinate = {.y = first_row},
    };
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
