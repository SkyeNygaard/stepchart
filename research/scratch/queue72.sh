#!/bin/bash
# 2026-11-17 (NOTEBOOK "Frontier: a chart shaped together"): the fill-in rhythm network (fill.py) - trained once, then a
# chart written in several ways from the same network, scored like free_run.py. Waits for queue71. Scratch scripts only.
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"
while pgrep -f "queue71.sh" > /dev/null; do sleep 10; done
echo "starts $(date +%H:%M)"
$PY $R/fill.py train f2_try 300 > runs/train_f2_try.log 2>&1 || { echo "trial FAILED: $(tail -2 runs/train_f2_try.log | cut -c1-300)"; exit 1; }
grep "^step 300\|FINAL" runs/train_f2_try.log | cut -c1-330
sps=$(grep "^step 300" runs/train_f2_try.log | sed 's/.*| \([0-9.]*\) s\/step.*/\1/')
awk -v s="$sps" 'BEGIN { exit !(s + 0 > 0 && s + 0 <= 0.6) }' || { echo "STOPPED: $sps s a step - 6,000 steps would pass an hour"; exit 1; }
rm -rf runs/f2_try
$PY $R/fill.py train f2 6000 > runs/train_f2.log 2>&1 || { echo "f2 FAILED: $(tail -2 runs/train_f2.log | cut -c1-300)"; exit 1; }
grep "^step" runs/train_f2.log | awk 'NR % 2 == 0' | cut -c1-230; grep FINAL runs/train_f2.log | cut -c1-330; echo "f2 trained $(date +%H:%M)"
$PY $R/fill.py eval f2 ar:f1s once rand16 conf16 ltr16 conf64 > runs/fill_f2.log 2>&1; grep -v -i "warn\|pkg_res" runs/fill_f2.log | cut -c1-330
echo "16-pass ways done $(date +%H:%M)"
$PY $R/fill.py eval f2 conf0 ltr0 seeds=1 > runs/fill_f2_one.log 2>&1; grep "conf0\|ltr0" runs/fill_f2_one.log | cut -c1-330
echo "finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
