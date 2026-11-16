#!/bin/bash
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
run() { tag=$1; shift; rm -rf songs_eval; $PY -W ignore src/endtoend.py 30 val keep=true "$@" > runs/e2e_sub_$tag.log 2>&1 && cp runs/endtoend_val.json runs/endtoend_val_sub_$tag.json && rm -rf songs_eval_$tag && mv songs_eval songs_eval_$tag && echo "$tag done"; }
run base2
run fair05 bars_keep_fair=true bars_keep=0.5
run fair10 bars_keep_fair=true bars_keep=1.0
run guide2 bars_guide=2.0
run shape echo_shape=0.25
run tries2 arrow_tries=2
run inst 'inst_bias=[0.9,-0.5,0.9]'
echo finished
