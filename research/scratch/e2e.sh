#!/bin/bash
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
$PY -W ignore src/endtoend.py 999 test rhythm= arrows=a3 > runs/e2e_old_a3.log 2>&1
$PY -W ignore src/endtoend.py 999 test rhythm=runs/rhythm.pkl arrows=a3 > runs/e2e_mem_a3.log 2>&1
$PY -W ignore src/endtoend.py 999 test rhythm=runs/rhythm.pkl arrows=a4 jack_bias=0.3 jump_bias=0.1 > runs/e2e_mem_a4.log 2>&1
tail -3 runs/e2e_old_a3.log runs/e2e_mem_a3.log runs/e2e_mem_a4.log
