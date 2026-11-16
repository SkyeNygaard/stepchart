#!/bin/bash
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
n=0; until [ -e runs/endtoend_test_style.json ] || [ $n -ge 120 ]; do sleep 15; n=$((n+1)); done
run() { split=$1; tag=$2; shift; shift; $PY -W ignore src/endtoend.py 999 $split "$@" > runs/e2e_${split}_$tag.log 2>&1; cp runs/endtoend_$split.json runs/endtoend_${split}_$tag.json; }
run val echo2 echo_mirror=0.05 echo_copy=0.07
run val alt05 echo_mirror=0.05 echo_copy=0.07 rhythm_alternate=0.5
run val alt10 echo_mirror=0.05 echo_copy=0.07 rhythm_alternate=1.0
echo done
