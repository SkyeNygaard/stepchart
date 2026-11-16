#!/bin/bash
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
B="bars_own=3 bars_keep_fair=true bars_keep=0.5 echo_shape=[0.12,0.5] down_jump=0.4 inst_bias=[0.6,-0.7,0.6,-0.25,0.25]"
run() { tag=$1; shift; rm -rf songs_eval; $PY -W ignore src/endtoend.py 30 val keep=true "$@" > runs/e2e_sub_$tag.log 2>&1 && cp runs/endtoend_val.json runs/endtoend_val_sub_$tag.json && rm -rf songs_eval_$tag && mv songs_eval songs_eval_$tag && echo "$tag done"; }
run final $B
run final_g15 $B bars_guide=1.5
echo finished
