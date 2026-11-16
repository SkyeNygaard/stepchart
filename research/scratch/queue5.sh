#!/bin/bash
# confirmation on the 62 held-out test songs, default release style
cd ~/Programming/ddr-chart-gen
run() { tag=$1; shift; .venv/bin/python src/endtoend.py 62 test "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json; echo "done $tag $(date +%H:%M)"; }
run old bars=b2 vocal_led=false dynamics=0
run b3 bars=b3 vocal_led=false dynamics=0
run b3nd bars=b3 vocal_led=false dynamics=0 bars_dial=none
run b3d10 bars=b3 dynamics=1.0
run b3d5 bars=b3 dynamics=0.5
