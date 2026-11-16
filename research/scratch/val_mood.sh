#!/bin/bash
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
n=0; until [ -e runs/endtoend_val_section.json ] || [ $n -ge 60 ]; do sleep 15; n=$((n+1)); done
run() { tag=$1; shift; $PY -W ignore src/endtoend.py 999 val "$@" > runs/e2e_val_$tag.log 2>&1; cp runs/endtoend_val.json runs/endtoend_val_$tag.json; }
run mood05 echo_mirror=0.05 echo_copy=0.07 rhythm_section_bars=8 rhythm_mood=0.5
run mood10 echo_mirror=0.05 echo_copy=0.07 rhythm_section_bars=8 rhythm_mood=1.0
echo done
