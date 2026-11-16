#!/bin/bash
# After queue14 (one GPU job at a time): the half-bar rhythm model b5 in the whole pipeline, against the clean baseline fin3.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue14.sh" > /dev/null; do /bin/sleep 30; done
echo "GPU free $(date +%H:%M)"
cp runs/endtoend_test.json $S/endtoend_test_keep.json
.venv/bin/python src/endtoend.py 62 test bars=b5 > runs/e2e_t2_b5.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_b5.json
cp $S/endtoend_test_keep.json runs/endtoend_test.json
echo "finished $(date +%H:%M)"
