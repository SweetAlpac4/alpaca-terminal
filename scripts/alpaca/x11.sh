#!/usr/bin/env bash
# A separate X display and message bus keep synthetic input away from the desktop.
set -euo pipefail
dir=$(cd "$(dirname "$0")" && pwd)
export GDK_BACKEND=x11 XDG_SESSION_TYPE=x11 LIBGL_ALWAYS_SOFTWARE=1 LP_NUM_THREADS=1
export GSK_RENDERER=gl GSETTINGS_BACKEND=memory GTK_A11Y=none
unset WAYLAND_DISPLAY
exec xvfb-run -a -s '-screen 0 1440x900x24 -nolisten tcp' \
  dbus-run-session --config-file="$dir/session.conf" -- "$@"
