#!/bin/bash
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
run() { tag=$1; shift; $PY -W ignore src/endtoend.py 999 val "$@" > runs/e2e_val_$tag.log 2>&1; cp runs/endtoend_val.json runs/endtoend_val_$tag.json; }
run echo echo_mirror=0.05 echo_copy=0.07
run habit echo_mirror=0.05 echo_copy=0.07 rhythm_temp=0.6
run section echo_mirror=0.05 echo_copy=0.07 rhythm_temp=0.6 rhythm_section_bars=8 rhythm_mood=0.5
echo done
