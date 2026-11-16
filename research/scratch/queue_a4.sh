#!/bin/bash
# after a4 finishes training: its test score, then the critic for a3, a4, and a4 with the new input blanked (same 120 test charts)
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
n=0; until grep -q "== step 12000" runs_a4.log || [ $n -ge 120 ]; do sleep 15; n=$((n+1)); done
sleep 20
$PY -W ignore src/arrows.py eval --name a4 > runs/a4/eval_test.log 2>&1
$PY -W ignore src/flow.py 120 mps test 0 0 a3 > runs/critic_a3.log 2>&1
$PY -W ignore src/flow.py 120 mps test 0 0 a4 > runs/critic_a4.log 2>&1
$PY -W ignore src/flow.py 120 mps test 0 0 a4 off > runs/critic_a4_noref.log 2>&1
echo done
