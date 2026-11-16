#!/bin/bash
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
run() { tag=$1; shift; .venv/bin/python src/endtoend.py 62 test "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json; echo "done $tag $(date +%H:%M)"; }
run s_voc bars= dynamics=0
run s_d5 bars= dynamics=0.5
cp $S/endtoend_test_keep.json runs/endtoend_test.json
