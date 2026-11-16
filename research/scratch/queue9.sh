#!/bin/bash
# temperature as a creativity dial: 30 validation songs, rhythm and arrows separately
cd ~/Programming/ddr-chart-gen
run() { tag=$1; shift; .venv/bin/python src/endtoend.py 30 val "$@" > runs/e2e_n_$tag.log 2>&1 && mv runs/endtoend_val.json runs/endtoend_val_n_$tag.json; echo "done $tag $(date +%H:%M)"; }
cp runs/endtoend_val.json /tmp/endtoend_val_keep.json
run T_base
run T_r08 bars_temp=0.8
run T_r12 bars_temp=1.2
run T_a08 arrow_temp=0.8
run T_a12 arrow_temp=1.2
cp /tmp/endtoend_val_keep.json runs/endtoend_val.json
