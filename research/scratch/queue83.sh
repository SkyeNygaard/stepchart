#!/bin/bash
# 2026-11-17 (NOTEBOOK "Plan: the two conditions that differ from the copying check"): f4 at random over 32 passes, told the
# human chart's own style and/or given the human's easier chart. A measurement, about 5 minutes.
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"; clean() { grep -v -i "warn\|pkg_res" | grep -v "validation charts of"; }
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue(7[0-9]|8[0-2])\.sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
echo "--- identity: flag off must give the line of 2:15 pm (rand32 agree 0.687, same as the bar before 23.6%, sound-alike 51.7%; bands 1.06 / 1.01 / 0.93 / 0.85)"
GUIDE=1 $PY $R/fill_bands.py f4 rand32 seeds=2 2>&1 | clean | cut -c1-300
for own in code below code,below; do echo "--- OWN=$own"; OWN=$own GUIDE=1 $PY $R/fill_bands.py f4 rand32 seeds=2 2>&1 | clean | cut -c1-300; done
echo "finished $(date +%H:%M)"
