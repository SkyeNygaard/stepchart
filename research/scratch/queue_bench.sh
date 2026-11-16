#!/bin/bash
# scoreboard + arrow test + whole-pipeline test, one GPU job at a time
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
$PY -W ignore src/bench.py v3 level   > runs/v3/bench_level.log 2>&1
$PY -W ignore src/bench.py v3 slot    > runs/v3/bench_slot.log 2>&1
$PY -W ignore src/bench.py v3 told    > runs/v3/bench_told.log 2>&1
$PY -W ignore src/bench.py v2 typical > runs/v2/bench_typical.log 2>&1
$PY -W ignore src/arrows.py eval --name a3 > runs/a3/eval_test.log 2>&1
$PY -W ignore src/endtoend.py         > runs/endtoend_v3a3.log 2>&1
touch data/queue_bench_done
tail -2 runs/v3/bench_level.log runs/v3/bench_slot.log runs/v3/bench_told.log runs/v2/bench_typical.log runs/a3/eval_test.log runs/endtoend_v3a3.log
