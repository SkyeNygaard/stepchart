#!/bin/bash
cd ~/Programming/ddr-chart-gen
run() { tag=$1; shift; .venv/bin/python src/endtoend.py 30 val "$@" > runs/e2e_n_$tag.log 2>&1 && mv runs/endtoend_val.json runs/endtoend_val_n_$tag.json; echo "done $tag $(date +%H:%M)"; }
run p_old pack=own bars=b2 vocal_led=false dynamics=0
run p_b3 pack=own bars=b3 vocal_led=false dynamics=0
run p_b3nd pack=own bars=b3 vocal_led=false dynamics=0 bars_dial=none
