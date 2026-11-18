#!/bin/bash
# 2026-11-17: takes over from queue75 once its one-per-pass stage (already running) ends: the settling schedules Skye
# asked about (fill2.py, a few minutes), then the cleanup queue (queue73.sh), then the data test (queue76.sh).
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"
while pgrep -f "fill.py eval f2 rand0" > /dev/null; do sleep 5; done
echo "one-per-pass ways done $(date +%H:%M)"; grep "rand0\|conf0\|ltr0\|Error" runs/fill_f2_one.log | cut -c1-360
if $PY $R/fill2.py f2 grow_4.5_16 flat_2.25_16 songs=6 seeds=1 > runs/fill2_sched_try.log 2>&1; then
  $PY $R/fill2.py f2 fade_4.5_16 grow_4.5_16 flat_2.25_16 fade_3_16 fade_6_16 grow_2_16 > runs/fill2_sched.log 2>&1; grep -v -i "warn\|pkg_res" runs/fill2_sched.log | tail -n +2 | cut -c1-360
else echo "schedule trial FAILED: $(tail -2 runs/fill2_sched_try.log | cut -c1-300)"; fi
echo "schedules done $(date +%H:%M)"
bash $R/queue73.sh
bash $R/queue76.sh
