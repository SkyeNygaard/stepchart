#!/bin/bash
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
B="bars_own=3 bars_keep_fair=true bars_keep=0.5 echo_shape=[0.12,0.6] down_jump=0.4 inst_bias=[0.9,-0.7,1.2,-0.25,0.35]"
run() { tag=$1; shift; rm -rf songs_eval; $PY -W ignore src/endtoend.py 30 val keep=true "$@" > runs/e2e_sub_$tag.log 2>&1 && cp runs/endtoend_val.json runs/endtoend_val_sub_$tag.json && rm -rf songs_eval_$tag && mv songs_eval songs_eval_$tag && echo "$tag done"; }
run bundle $B
run bundle_t2 $B arrow_tries=2
run bundle_t2g15 $B arrow_tries=2 bars_guide=1.5
run bundle_t2g20 $B arrow_tries=2 bars_guide=2.0
echo finished
