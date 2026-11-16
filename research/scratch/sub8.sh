#!/bin/bash
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
run() { tag=$1; shift; $PY -W ignore src/endtoend.py 30 val "$@" > runs/e2e_sub_$tag.log 2>&1 && cp runs/endtoend_val.json runs/endtoend_val_sub_$tag.json && echo "$tag done"; }
run base
run own bars_own=3
run nodial bars_dial=none
run echo echo_copy=0.0 echo_mirror=0.08
run tries arrow_tries=3
run downjump down_jump=0.4
run keep03 bars_keep=0.3
echo finished
