#!/bin/bash
# whole pipeline on VALIDATION songs: today's settings, then rhythm temperature and mirror chance; the judge scores each
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
run() { tag=$1; shift; $PY -W ignore src/endtoend.py 999 val "$@" > runs/e2e_val_$tag.log 2>&1; cp runs/endtoend_val.json runs/endtoend_val_$tag.json; }
run base
run t05m05 rhythm_temp=0.5 echo_mirror=0.05
run t07m10 rhythm_temp=0.7 echo_mirror=0.10
run t00m10 echo_mirror=0.10
echo done
