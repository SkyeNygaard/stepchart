#!/bin/bash
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
run() { tag=$1; shift; rm -rf songs_eval; $PY -W ignore src/endtoend.py 999 test "$@" > runs/e2e_t_$tag.log 2>&1 && cp runs/endtoend_test.json runs/endtoend_test_t_$tag.json && echo "$tag done"; }
run base
run bundle bars_own=3 bars_keep_fair=true bars_keep=0.5 bars_guide=1.5 'echo_shape=[0.12,0.5]' down_jump=0.4 'inst_bias=[0.6,-1.0,0.6,-0.25,0.25]' echo_copy=0.0
echo finished
