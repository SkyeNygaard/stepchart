#!/bin/bash
# 2026-11-17 (NOTEBOOK "Plan: does f5 scale with data?"): f6 = f5's recipe on 6,611 songs for 12,000 steps; f5 and f6 written
# from nothing on the standard and the wider validation panels. Waits for every job of the project.
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"; clean() { grep -v -i "warn\|pkg_res"; }
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue(7[0-9]|8[0-7])\.sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
LTR=1 POINT=1 WIDE=1 $PY $R/fill.py train f6_try 40 > runs/train_f6_try.log 2>&1 || { echo "trial training FAILED: $(tail -2 runs/train_f6_try.log)"; exit 1; }
CODE=level GUIDE=1 $PY $R/fill2.py f6_try write songs=8 seeds=1 panel=valx 2>&1 | clean | tail -1 | cut -c1-160; [ ${PIPESTATUS[0]} -eq 0 ] || { echo "trial scoring FAILED"; exit 1; }
echo "trial passed $(date +%H:%M)"
echo "--- f5 again with the window fix, standard panel, then the wider panel"
CODE=level GUIDE=1 $PY $R/fill2.py f5 write seeds=2 2>&1 | clean | grep "write" | cut -c1-330
CODE=level GUIDE=1 $PY $R/fill2.py f5 write seeds=2 panel=valx 2>&1 | clean | grep "write\|validation charts of" | cut -c1-330
echo "--- f6 training $(date +%H:%M)"
LTR=1 POINT=1 WIDE=1 $PY $R/fill.py train f6 12000 > runs/train_f6.log 2>&1 || { echo "training FAILED: $(tail -2 runs/train_f6.log)"; exit 1; }
grep "training charts of\|^step [0-9]*000 \|FINAL" runs/train_f6.log | cut -c1-215
$PY $R/fill_copy.py f6 2>&1 | clean | cut -c1-330
echo "--- f6 written left to right, standard panel (by band and family), then the wider panel"
CODE=level GUIDE=1 $PY $R/fill_bands.py f6 write by=both seeds=2 2>&1 | clean | cut -c1-330
CODE=level GUIDE=1 $PY $R/fill2.py f6 write seeds=2 panel=valx 2>&1 | clean | grep "write" | cut -c1-330
echo "finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
