#!/bin/bash
# 2026-11-17 (NOTEBOOK "Plan: the fill-in network on all eligible songs"): (1) the control f2's lead owes - the two
# left-to-right networks at a cooler draw; (2) f3 = f2's recipe on the wider set (WIDE=1), after a few seconds of every
# stage on this device; (3) f3 and f2 on the standard panel and on the wider panel. Waits for queue75 (which ends with
# the cleanup queue).
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"
while pgrep -f "queue75.sh|queue73.sh" > /dev/null; do sleep 10; done
echo "starts $(date +%H:%M)"
for d in 0.9 0.95; do $PY $R/free_run.py mps s_base:base f1s:fine draw=$d > runs/free_run_draw$d.log 2>&1; echo "left to right at draw $d:"; grep "s_base\|f1s\|Error" runs/free_run_draw$d.log | cut -c1-330; done
{ WIDE=1 $PY $R/fill.py train f3_try 30 > runs/train_f3_try.log 2>&1 && $PY $R/fill2.py f3_try once mg16 songs=6 seeds=1 panel=valx >> runs/train_f3_try.log 2>&1; } || { echo "f3 trial FAILED: $(tail -2 runs/train_f3_try.log | cut -c1-300)"; exit 1; }
grep "training charts\|^step 30\|mg16" runs/train_f3_try.log | cut -c1-260; rm -rf runs/f3_try
WIDE=1 $PY $R/fill.py train f3 6000 > runs/train_f3.log 2>&1 || { echo "f3 FAILED: $(tail -2 runs/train_f3.log | cut -c1-300)"; exit 1; }
grep "training charts" runs/train_f3.log; grep "^step" runs/train_f3.log | awk 'NR % 2 == 0' | cut -c1-230; grep FINAL runs/train_f3.log | cut -c1-330; echo "f3 trained $(date +%H:%M)"
echo "standard panel, f3:"; $PY $R/fill2.py f3 once rand16 mg16 > runs/fill2_f3.log 2>&1; grep -v -i "warn\|pkg_res" runs/fill2_f3.log | cut -c1-360
echo "wider panel, f3:"; $PY $R/fill2.py f3 once rand16 mg16 panel=valx > runs/fill2_f3_valx.log 2>&1; grep -v -i "warn\|pkg_res" runs/fill2_f3_valx.log | cut -c1-360
echo "wider panel, f2:"; $PY $R/fill2.py f2 once rand16 mg16 panel=valx > runs/fill2_f2_valx.log 2>&1; grep -v -i "warn\|pkg_res" runs/fill2_f2_valx.log | tail -n +2 | cut -c1-360
echo "finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
