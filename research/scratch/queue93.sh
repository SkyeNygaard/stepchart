#!/bin/bash
# 2026-11-17 (NOTEBOOK "Plan: copying by level band, written from nothing"): copy_bands.py on f5 and f6. Waits for every job of the project.
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"; clean() { grep -v -i "warn\|pkg_res"; }
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue(8[0-9]|9[0-2])\.sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
for net in f5 f6; do CODE=level GUIDE=1 $PY $R/copy_bands.py $net 2>&1 | clean | grep -v "^  write\|validation charts of 120" | cut -c1-260; done
echo "finished $(date +%H:%M)"
