#!/bin/bash
# 2026-11-17: the settling schedules (fill2.py), then the data test (queue76.sh) - after EVERYTHING of this project that
# is running has ended. (queue77 was started on the belief that the cleanup queue had not begun; it had, and for about
# 15 s two jobs shared the GPU. From here on a queue waits for every project job, not for a queue it names.)
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue7[0-7].sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
if $PY $R/fill2.py f2 grow_4.5_16 flat_2.25_16 songs=6 seeds=1 > runs/fill2_sched_try.log 2>&1; then
  $PY $R/fill2.py f2 fade_4.5_16 grow_4.5_16 flat_2.25_16 fade_3_16 fade_6_16 grow_2_16 > runs/fill2_sched.log 2>&1; grep -v -i "warn\|pkg_res" runs/fill2_sched.log | tail -n +2 | cut -c1-360
else echo "schedule trial FAILED: $(tail -2 runs/fill2_sched_try.log | cut -c1-300)"; fi
echo "schedules done $(date +%H:%M)"
bash $R/queue76.sh
