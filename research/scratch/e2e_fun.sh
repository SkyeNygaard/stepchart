#!/bin/bash
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
$PY -W ignore src/endtoend.py 999 test rhythm=runs/rhythm_runs.pkl tidy=false > runs/e2e_runs.log 2>&1
$PY -W ignore src/endtoend.py 999 test rhythm=runs/rhythm_runs.pkl tidy=true > runs/e2e_runs_tidy.log 2>&1
echo done
