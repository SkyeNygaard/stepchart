#!/bin/bash
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
$PY -W ignore src/calibrate.py v3 a4 runs/rhythm.pkl > /dev/null 2>&1
run() { split=$1; tag=$2; shift; shift; $PY -W ignore src/endtoend.py 999 $split "$@" > runs/e2e_${split}_$tag.log 2>&1; cp runs/endtoend_$split.json runs/endtoend_${split}_$tag.json; }
run val style echo_mirror=0.05 echo_copy=0.07 style_variety=true
run test echo echo_mirror=0.05 echo_copy=0.07
run test style echo_mirror=0.05 echo_copy=0.07 style_variety=true
echo done
