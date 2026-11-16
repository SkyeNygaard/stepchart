#!/bin/bash
# whole-pipeline runs on the 30 validation songs, one after another: bash queue1.sh
cd ~/Programming/ddr-chart-gen
run() { tag=$1; shift; .venv/bin/python src/endtoend.py 30 val "$@" > runs/e2e_n_$tag.log 2>&1 && mv runs/endtoend_val.json runs/endtoend_val_n_$tag.json; echo "done $tag $(date +%H:%M)"; }
run old bars=b2 vocal_led=false dynamics=0
run b3 bars=b3 vocal_led=false dynamics=0
run b3d5 bars=b3 dynamics=0.5
run b3d10 bars=b3 dynamics=1.0
