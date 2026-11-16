#!/bin/bash
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
$PY -W ignore src/endtoend.py 20 val bars=b1 bars_keep=0 > runs/e2e_val_bars_keep0_20.log 2>&1
$PY -W ignore src/endtoend.py 20 val > runs/e2e_val_now_20.log 2>&1
$PY -W ignore src/endtoend.py 999 val bars=b1 bars_keep=0.5 > runs/e2e_val_bars_keep05.log 2>&1; cp runs/endtoend_val.json runs/endtoend_val_bars_keep05.json
grep -h "reappear" runs/e2e_val_bars_keep0_20.log runs/e2e_val_now_20.log runs/e2e_val_bars_keep05.log
