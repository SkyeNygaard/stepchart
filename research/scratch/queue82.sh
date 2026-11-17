#!/bin/bash
# 2026-11-17 (NOTEBOOK "Plan: revise the chart after it is written"): f4 written at random, then K revision sweeps of a
# random 15%; f2 beside it. No training. Waits for every job of the project.
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"; clean() { grep -v -i "warn\|pkg_res"; }
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue(7[0-9]|8[01])\.sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
GUIDE=1 $PY $R/fill2.py f4 sweep_15_2 songs=8 seeds=1 2>&1 | clean | tail -1 | cut -c1-200; [ ${PIPESTATUS[0]} -eq 0 ] || { echo "trial FAILED"; exit 1; }
echo "trial passed $(date +%H:%M)"
GUIDE=1 $PY $R/fill2.py f4 sweep_15_8 sweep_15_16 sweep_15_32 sweep_15_64 seeds=2 2>&1 | clean | cut -c1-330
echo "--- f2, the same"
GUIDE=1 $PY $R/fill2.py f2 sweep_15_32 seeds=2 2>&1 | clean | grep sweep | cut -c1-330
echo "--- f4 sweep_15_32 by level band, then by family and difficulty"
GUIDE=1 $PY $R/fill_bands.py f4 sweep_15_32 2>&1 | clean | grep levels | cut -c1-200
GUIDE=1 $PY $R/fill_bands.py f4 sweep_15_32 by=style 2>&1 | clean | grep -v "validation charts of\|sweep_15_32 " | cut -c1-200
echo "finished $(date +%H:%M)"
