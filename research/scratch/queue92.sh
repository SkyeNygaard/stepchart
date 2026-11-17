#!/bin/bash
# 2026-11-17: queue90 again (keyed_free.py failed on its count check; fixed 6:50 pm). Waits for every job of the project.
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"; clean() { grep -v -i "warn\|pkg_res"; }
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue(7[0-9]|8[0-9]|9[01])\.sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
for net in f5 f6; do CODE=level GUIDE=1 $PY $R/keyed_free.py $net 2>&1 | clean | grep -v "^  write\|validation charts of" | cut -c1-200; done
echo "finished $(date +%H:%M)"
