#!/bin/bash
# quality-weighted fine-tune of the timing model, then its scoreboard; waits for the benchmark queue
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
n=0; until [ -e data/queue_bench_done ] || [ $n -ge 720 ]; do sleep 20; n=$((n+1)); done
[ -e data/queue_bench_done ] || { echo "benchmark queue never finished; not starting training"; exit 1; }
$PY -W ignore src/place3.py train --name v3q --init v3 --quality --no-fanmix --steps 4000 --lr 1.5e-4 > runs_v3q.log 2>&1
$PY -W ignore src/bench.py v3q level > runs/v3q/bench_level.log 2>&1
tail -3 runs_v3q.log; tail -6 runs/v3q/bench_level.log
