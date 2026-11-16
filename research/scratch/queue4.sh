#!/bin/bash
cd ~/Programming/ddr-chart-gen
run() { tag=$1; shift; .venv/bin/python src/endtoend.py 30 val "$@" > runs/e2e_n_$tag.log 2>&1 && mv runs/endtoend_val.json runs/endtoend_val_n_$tag.json; echo "done $tag $(date +%H:%M)"; }
run p_b3nd_noown pack=own bars=b3 vocal_led=false dynamics=0 bars_dial=none bars_own=0
run p_b3nd_g1 pack=own bars=b3 vocal_led=false dynamics=0 bars_dial=none bars_guide=1.0
