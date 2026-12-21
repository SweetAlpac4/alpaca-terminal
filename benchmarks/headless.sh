#!/usr/bin/env bash
# Start only a private headless compositor. Never pass a desktop socket to clients.
set -euo pipefail
bus=$(realpath "$(dirname "$0")/../scripts/alpaca/session.conf")
awk '/^MemAvailable:/ {ok = ($2 >= 2097152)} END {exit !ok}' /proc/meminfo || {
    echo 'Less than 2 GiB available for runtime tests' >&2
    exit 1
}
pid=
home=$(mktemp -d)
cleanup() {
    if [[ -n ${pid:-} ]]; then
        kill "$pid" 2>/dev/null || true
        wait "$pid" || true
    fi
    python3 -c 'import shutil,sys; shutil.rmtree(sys.argv[1])' "$home"
}
trap cleanup EXIT
cat > "$home/config" <<'CONFIG'
output HEADLESS-1 mode 1280x800
output HEADLESS-1 bg #ffffff solid_color
default_border none
xwayland enable
exec printf '%s\n' "$WAYLAND_DISPLAY" "$SWAYSOCK" "$DISPLAY" > "$HOME/displays"
CONFIG
export HOME="$home" XDG_RUNTIME_DIR="$home" XDG_CONFIG_HOME="$home/configs"
export XDG_CACHE_HOME="$home/cache" XDG_DATA_HOME="$home/data" XDG_STATE_HOME="$home/state"
unset DISPLAY WAYLAND_DISPLAY WAYLAND_SOCKET SWAYSOCK XAUTHORITY DBUS_SESSION_BUS_ADDRESS
unset LIBGL_ALWAYS_SOFTWARE TMUX TMUX_PANE
export WLR_BACKENDS=headless WLR_RENDERER=gles2 WLR_RENDER_DRM_DEVICE=/dev/dri/renderD128
export GSETTINGS_BACKEND=memory GTK_A11Y=none GSK_RENDERER=gl
sway -c "$home/config" -d > "$home/log" 2>&1 &
pid=$!
export TEST_SWAY_PID="$pid"
for ((i=0; i<100; i++)); do
    if [[ -s $home/displays ]]; then break; fi
    kill -0 "$pid" 2>/dev/null || break
    sleep .05
done
if [[ ! -s $home/displays ]]; then tail -40 "$home/log" >&2; exit 1; fi
mapfile -t sockets < "$home/displays"
export WAYLAND_DISPLAY="${sockets[0]}" SWAYSOCK="${sockets[1]}" DISPLAY="${sockets[2]}"
[[ -S $home/$WAYLAND_DISPLAY && -S $SWAYSOCK && $SWAYSOCK == "$home/"* ]]
grep -i 'GL renderer' "$home/log" >&2
export GDK_BACKEND="${1:?supply wayland or x11}" XDG_SESSION_TYPE="$1"
case $1 in
    wayland) unset DISPLAY ;;
    x11) [[ $DISPLAY =~ ^:[0-9]+$ ]] ;;
    *) exit 2 ;;
esac
shift
dbus-run-session --config-file="$bus" -- "$@"
