#!/usr/bin/env bash
# Run private Xvfb regressions and paired native export benchmarks.
set -euo pipefail
baseline=$(realpath -e "${1:?pass the verified develop executable}")
candidate=$(realpath -e "${2:?pass the candidate executable}")
out=${3:?pass a new output directory}
bench=$(cd "$(dirname "$0")" && pwd)
mkdir "$out"

run() {
    local name=$1 binary=$2
    shift 2
    echo "$name"
    "$bench/../scripts/alpaca/x11.sh" python3 -B "$bench/export-action.py" \
        "$binary" "$out/$name.jsonl" "$@" > "$out/$name.log" 2>&1
}

compare() {
    local name=$1
    shift
    run "$name" "$baseline" --candidate "$candidate" "$@"
}

# Repeat idle exports in the same process. Exercise reflow and pruning
# before selecting a range, plus exact history export during PTY updates.
compare selection-html --pairs 2 --rows 512 --scope selection --emit html \
    --compressed --resize --limit-lines 300 --repeat 2 --recovery 0
compare history-plain --pairs 2 --rows 12000 --emit plain \
    --compressed --resize --limit-lines 1300 --repeat 2 --recovery 0
compare screen-vt --pairs 2 --rows 512 --scope screen --repeat 2 --recovery 0
compare alternate-history --pairs 2 --rows 512 --alternate --repeat 2 --recovery 0
compare overwrite --pairs 2 --compressed --active --active-kind overwrite --recovery 0
run allocation-failure "$candidate" --rows 90000 --compressed --pairs 2 \
    --probe oom --failure oom --recovery 0
run writer-failure "$candidate" --rows 512 --pairs 2 \
    --probe preserved --failure writer --recovery 0

# All exports below are through GTK. Compare the actual previous build first,
# then compare both lock durations with the same traced candidate executable.
compare short-resident --rows 512 --pairs 8 --recovery 1
compare short-compressed --rows 512 --compressed --pairs 8 --recovery 1
compare long-resident --pairs 10 --recovery 1 5
compare long-compressed --compressed --pairs 10 --recovery 1 5
compare active-compressed --compressed --active --pairs 20 --recovery 1
run lock-resident "$candidate" --candidate "$candidate" --reference-probe live \
    --probe preserved --pairs 8 --recovery 0
run lock-compressed "$candidate" --candidate "$candidate" --reference-probe live \
    --probe preserved --compressed --pairs 8 --recovery 0
run lock-active "$candidate" --candidate "$candidate" --reference-probe live \
    --probe preserved --compressed --active --pairs 8 --recovery 0
