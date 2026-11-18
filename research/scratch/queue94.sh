#!/bin/bash
# 2026-11-17 (NOTEBOOK "Plan: f7 = f6 + likeness in ranges"): train f7, then copying with the human chart in view, then written from nothing
# (standard panel with copying by band, then the wider panel). Waits for every job of the project.
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"; clean() { grep -v -i "warn\|pkg_res"; }
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue(8[0-9]|9[0-3])\.sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
LTR=1 POINT=1 WIDE=1 LIKE=1 $PY $R/fill.py train f7_try 40 > runs/train_f7_try.log 2>&1 || { echo "trial training FAILED: $(tail -2 runs/train_f7_try.log)"; exit 1; }
$PY $R/fill_copy.py f7_try 2>&1 | clean | tail -1 | cut -c1-200; [ ${PIPESTATUS[0]} -eq 0 ] || { echo "trial copy check FAILED"; exit 1; }
echo "trial passed $(date +%H:%M:%S)"
echo "--- f7 training $(date +%H:%M)"
LTR=1 POINT=1 WIDE=1 LIKE=1 $PY $R/fill.py train f7 12000 > runs/train_f7.log 2>&1 || { echo "training FAILED: $(tail -2 runs/train_f7.log)"; exit 1; }
grep "000 train\|FINAL" runs/train_f7.log | cut -c1-200
$PY $R/fill_copy.py f7 2>&1 | clean | cut -c1-300
echo "--- f7 written from nothing, standard panel"; CODE=level GUIDE=1 $PY $R/copy_bands.py f7 2>&1 | clean | grep -v "validation charts of 120" | cut -c1-330
echo "--- wider panel"; CODE=level GUIDE=1 $PY $R/fill2.py f7 write seeds=2 panel=valx 2>&1 | clean | grep "write" | cut -c1-330
echo "finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
