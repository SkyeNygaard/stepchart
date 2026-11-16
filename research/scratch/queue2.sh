#!/bin/bash
cd ~/Programming/ddr-chart-gen
run() { tag=$1; shift; .venv/bin/python src/endtoend.py 30 val "$@" > runs/e2e_n_$tag.log 2>&1 && mv runs/endtoend_val.json runs/endtoend_val_n_$tag.json; echo "done $tag $(date +%H:%M)"; }
run b3nd bars=b3 vocal_led=false dynamics=0 bars_dial=none
run b3nd_d10 bars=b3 dynamics=1.0 bars_dial=none
