#!/bin/bash
# after the quality-weighted run: (1) older arrow model on today's test set, (2) whole-pipeline test with yesterday's snapping code
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
n=0; until [ -e runs/v3q/bench_level.json ] || [ $n -ge 400 ]; do sleep 20; n=$((n+1)); done
[ -e runs/v3q/bench_level.json ] || { echo "v3q never finished"; exit 1; }
sleep 20
$PY -W ignore src/arrows.py eval --name a2 > runs/a2/eval_test.log 2>&1
$PY -W ignore /tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad/old/src/endtoend.py > runs/endtoend_v3a3_oldsnap.log 2>&1
cp runs/endtoend_test.json runs/endtoend_test_v3a3_oldsnap.json; cp runs/endtoend_test_v3a3.json runs/endtoend_test.json
tail -22 runs/endtoend_v3a3_oldsnap.log | cut -c1-200
