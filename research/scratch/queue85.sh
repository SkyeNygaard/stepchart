#!/bin/bash
# 2026-11-17 (NOTEBOOK "Plan: B (f5)"): the left-to-right pilot with the style for the level; f4 at random at style weight 1;
# then f5 = hear the whole song at once, write left to right (LTR=1 POINT=1), trained and scored. Waits for every job.
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"; clean() { grep -v -i "warn\|pkg_res"; }
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue(7[0-9]|8[0-4])\.sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
LTR=1 POINT=1 $PY $R/fill.py train f5_try 40 > runs/train_f5_try.log 2>&1 || { echo "trial training FAILED: $(tail -2 runs/train_f5_try.log)"; exit 1; }
GUIDE=1 $PY $R/fill2.py f5_try write songs=8 seeds=1 2>&1 | clean | tail -1 | cut -c1-200; [ ${PIPESTATUS[0]} -eq 0 ] || { echo "trial scoring FAILED"; exit 1; }
$PY $R/fill_copy.py f5_try 2>&1 | clean | tail -1 | cut -c1-260; [ ${PIPESTATUS[0]} -eq 0 ] || { echo "trial copy check FAILED"; exit 1; }
echo "trial passed $(date +%H:%M)"
echo "--- (1) the left-to-right pilot f1s, style by overall share (the line of this morning: agree 0.688, judge 0.683, bar before 32.4%, steps 0.95), then style for the level"
$PY $R/fill.py eval f2 ar:f1s seeds=2 2>&1 | clean | grep "ar:f1s" | cut -c1-330
CODE=level $PY $R/fill.py eval f2 ar:f1s seeds=2 2>&1 | clean | grep "ar:f1s" | cut -c1-330
echo "--- (2) f4 at random over 32 passes, style weight 1, style for the level, no sweeps"
CODE=level GUIDE=1 $PY $R/fill_bands.py f4 sweep_15_0 seeds=2 2>&1 | clean | grep -v "validation charts of" | cut -c1-330
echo "--- (3) f5 $(date +%H:%M)"
LTR=1 POINT=1 $PY $R/fill.py train f5 6000 > runs/train_f5.log 2>&1 || { echo "training FAILED: $(tail -2 runs/train_f5.log)"; exit 1; }
grep "^step [0-9]*000 \|FINAL" runs/train_f5.log | cut -c1-215
$PY $R/fill_copy.py f5 2>&1 | clean | cut -c1-330
echo "--- f5 written left to right, style for the level, weight 1"
CODE=level GUIDE=1 $PY $R/fill_bands.py f5 write by=both seeds=2 2>&1 | clean | cut -c1-330
echo "--- f5, style by overall share"
GUIDE=1 $PY $R/fill2.py f5 write seeds=2 2>&1 | clean | grep "write" | cut -c1-330
echo "finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
