#!/bin/bash
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
$PY -W ignore src/library.py data/my_picks.tsv mps steps > data/regen_steps.log 2>&1
$PY -W ignore src/library.py data/demo_audio mps steps >> data/regen_steps.log 2>&1
$PY -W ignore src/library.py >> data/regen_steps.log 2>&1
echo "done steps $(date +%H:%M)"
