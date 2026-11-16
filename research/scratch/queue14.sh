#!/bin/bash
# After queue13 (one GPU job at a time): the craft checks on the kept test charts (same songs and levels as the human
# charts), a clean baseline run carrying the stamina-in-seconds measures, then the same kept run with freeze lengths
# drawn closer to the likeliest one (hold_temp 0.5) and the craft checks again.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue13.sh" > /dev/null; do /bin/sleep 30; done
echo "GPU free $(date +%H:%M)"
.venv/bin/python $S/craft_checks.py same > runs/craft_same_v3e.txt 2>&1; echo "craft checks on the kept run done"
cp runs/endtoend_test.json $S/endtoend_test_keep.json
run() { tag=$1; shift; .venv/bin/python src/endtoend.py 62 test "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json; echo "done $tag $(date +%H:%M)"; }
run fin3
run v3e_hold placer=v3e hold_temp=0.5 keep=true
.venv/bin/python $S/craft_checks.py same > runs/craft_same_v3e_hold.txt 2>&1
cp $S/endtoend_test_keep.json runs/endtoend_test.json
echo "finished $(date +%H:%M)"
