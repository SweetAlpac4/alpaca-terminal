#!/usr/bin/env bash
# Use disposable FUSE mounts as the native export's temporary destination.
set -euo pipefail
fixture=$(realpath -e "${1:?pass the compiled slow-export-fs fixture}")
baseline=$(realpath -e "${2:?pass the verified develop executable}")
candidate=$(realpath -e "${3:?pass the verified candidate executable}")
out=${4:?pass a new report directory}
bench=$(cd "$(dirname "$0")" && pwd)
mkdir "$out"
scratch=$(mktemp -d)
worker=
cleanup() {
    if [[ -n $worker ]]; then
        if mountpoint -q "$scratch/mount"; then
            fusermount3 -u "$scratch/mount" || return
        else
            kill "$worker" 2>/dev/null || true
        fi
        wait "$worker" || true
    fi
    rmdir "$scratch/mount" "$scratch/backing" "$scratch"
}
trap cleanup EXIT
mkdir -m 700 "$scratch/mount" "$scratch/backing"

start_mount() {
    local name=$1 delay=$2 fault=$3
    "$fixture" "$scratch/backing" "$scratch/mount" "$delay" "$fault" > "$out/$name.fs.log" 2>&1 &
    worker=$!
    for ((attempt=0; attempt<40; attempt++)); do
        if mountpoint -q "$scratch/mount"; then return; fi
        kill -0 "$worker" 2>/dev/null || break
        sleep .05
    done
    cat "$out/$name.fs.log" >&2
    return 1
}

stop_mount() {
    fusermount3 -u "$scratch/mount"
    wait "$worker"
    worker=
    [[ -z $(find "$scratch/backing" -mindepth 1 -print -quit) ]]
}

run() {
    local name=$1 binary=$2
    shift 2
    echo "$name"
    "$bench/../scripts/alpaca/x11.sh" python3 -B "$bench/export-action.py" \
        "$binary" "$out/$name.jsonl" --export-root "$scratch/mount" \
        --compressed --recovery 0 "$@" > "$out/$name.log" 2>&1
}

# The same pinned binary exposes both renderer-lock paths. Overwrite
# generates concurrent PTY traffic while keeping the history digest fixed.
start_mount direct 0 ok
run direct "$candidate" --candidate "$candidate" --reference-probe live \
    --probe preserved --active --active-kind overwrite --pairs 4
stop_mount

start_mount delayed 2 ok
run delayed "$candidate" --candidate "$candidate" --reference-probe live \
    --probe preserved --active --active-kind overwrite --pairs 6
run delayed-append "$baseline" --candidate "$candidate" --probe preserved --active --pairs 4
run queued-close "$baseline" --candidate "$candidate" --probe preserved --queue-close --pairs 1
stop_mount

start_mount error 2 io
run error "$candidate" --probe preserved --failure io --pairs 2
stop_mount

start_mount canceled 2 cancel
run canceled "$candidate" --probe preserved --failure canceled --pairs 2
stop_mount
