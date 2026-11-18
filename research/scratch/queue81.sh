#!/bin/bash
# 2026-11-17 (NOTEBOOK "Plan: hand the network every source it should copy"): f4 = f2's recipe and data plus three inputs
# per half bar (the bar before, the bar after, the later sound-alike; POINT=1), then the copying check and the charts
# written from nothing at random order, f2 beside it. Waits for every job of the project.
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"; clean() { grep -v -i "warn\|pkg_res"; }
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue(7[0-9]|80)\.sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
# a few seconds of EVERY stage on the GPU first (mistake 40)
POINT=1 $PY $R/fill.py train f4_try 30 > runs/train_f4_try.log 2>&1 || { echo "trial training FAILED: $(tail -2 runs/train_f4_try.log)"; exit 1; }
GUIDE=1 $PY $R/fill2.py f4_try once rand4 songs=8 seeds=1 2>&1 | clean | tail -2 | cut -c1-200; [ ${PIPESTATUS[0]} -eq 0 ] || { echo "trial scoring FAILED"; exit 1; }
$PY $R/fill_copy.py f4_try 0.5 2>&1 | clean | tail -1 | cut -c1-260; [ ${PIPESTATUS[0]} -eq 0 ] || { echo "trial copy check FAILED"; exit 1; }
echo "trial passed $(date +%H:%M)"
POINT=1 $PY $R/fill.py train f4 6000 > runs/train_f4.log 2>&1 || { echo "training FAILED: $(tail -2 runs/train_f4.log)"; exit 1; }
grep "^step [0-9]*000 \|FINAL" runs/train_f4.log | cut -c1-215
echo "--- (i) copying with the source in view, f4 (f2: bar before 48 -> 43.5, bar after 49 -> 44, earlier twin 60 -> 60, later twin 58 -> 51)"
$PY $R/fill_copy.py f4 2>&1 | clean | cut -c1-330
echo "--- (ii) written from nothing, validation charts, two seeds: f2"
GUIDE=1 $PY $R/fill2.py f2 rand32 rand64 seeds=2 2>&1 | clean | cut -c1-330
echo "--- f4"
GUIDE=1 $PY $R/fill2.py f4 once rand32 rand64 efade_0_32 seeds=2 2>&1 | clean | cut -c1-330
GUIDE=1 $PY $R/fill2.py f4 rand0 seeds=1 2>&1 | clean | grep rand0 | cut -c1-330
echo "--- by level band, rand32: f2 then f4"
GUIDE=1 $PY $R/fill_bands.py f2 rand32 2>&1 | clean | grep levels | cut -c1-200
GUIDE=1 $PY $R/fill_bands.py f4 rand32 2>&1 | clean | grep levels | cut -c1-200
echo "--- (iii) by family and difficulty, f4 rand32 (f2 rand32, Hard 16ths: ddr_ac 11.1, ddr_cs 7.4, itg 7.6, community 8.1)"
GUIDE=1 $PY $R/fill_bands.py f4 rand32 by=style 2>&1 | clean | grep -v "validation charts of\|rand32 " | cut -c1-200
echo "finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
