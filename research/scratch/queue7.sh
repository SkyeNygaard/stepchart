#!/bin/bash
# the step-by-step model on the 62 held-out songs, with and without today's additions; then its half of the library
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
cp runs/endtoend_test.json $S/endtoend_test_keep.json
run() { tag=$1; shift; .venv/bin/python src/endtoend.py 62 test "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json; echo "done $tag $(date +%H:%M)"; }
run s_off bars= dynamics=0 vocal_led=false
run s_on bars=
cp $S/endtoend_test_keep.json runs/endtoend_test.json
bash $S/rebuild_steps.sh
