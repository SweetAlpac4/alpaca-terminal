// Native caller control for timing a fixed synthetic event. Both callers use
// the same shared library, event, encoder options and fixed output capacity.
#include <ghostty/vt/key.h>

GhosttyResult alpaca_key_batch(GhosttyKeyEncoder encoder, GhosttyKeyEvent event,
                               GhosttyTerminal terminal, size_t count, size_t *total) {
    *total = 0;
    for (size_t i = 0; i < count; ++i) {
        if (terminal != NULL) ghostty_key_encoder_setopt_from_terminal(encoder, terminal);
        char buf[64];
        size_t len = 0;
        GhosttyResult rc = ghostty_key_encoder_encode(encoder, event, buf, sizeof(buf), &len);
        if (rc != GHOSTTY_SUCCESS) return rc;
        *total += len;
    }
    return GHOSTTY_SUCCESS;
}
