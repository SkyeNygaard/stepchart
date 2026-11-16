#!/bin/bash
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
run() { tag=$1; shift; $PY -W ignore src/endtoend.py 999 val "$@" > runs/e2e_val_$tag.log 2>&1; cp runs/endtoend_val.json runs/endtoend_val_$tag.json; }
run bars_keep15 bars=b1 keep=true
run bars_keep0 bars=b1 bars_keep=0
echo done
