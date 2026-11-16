#!/bin/bash
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
n=0; until [ -e runs/endtoend_val_mood10.json ] || [ $n -ge 80 ]; do sleep 15; n=$((n+1)); done
run() { tag=$1; shift; $PY -W ignore src/endtoend.py 999 val "$@" > runs/e2e_val_$tag.log 2>&1; cp runs/endtoend_val.json runs/endtoend_val_$tag.json; }
run tidy2 echo_mirror=0.05 echo_copy=0.07 tidy=true
run tidy4 echo_mirror=0.05 echo_copy=0.07 tidy=true tidy_slack=4 tidy_alike=0.6
echo done
