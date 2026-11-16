#!/bin/bash
# All four adopted changes together (runs/meta.json: v3e, b5, hold_temp 0.5, stamina) on the test songs, charts kept for the craft checks.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
cp runs/endtoend_test.json $S/endtoend_test_r15.json
.venv/bin/python src/endtoend.py 62 test keep=true > runs/e2e_t2_r16.log 2>&1 && cp runs/endtoend_test.json runs/endtoend_test_t2_r16.json
.venv/bin/python $S/craft_checks.py same > runs/craft_same_r16.txt 2>&1
echo "finished $(date +%H:%M)"
