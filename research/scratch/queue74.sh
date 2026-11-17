#!/bin/bash
# 2026-11-17: the fill-in network f2 is trained (queue72); its chart-writing crashed on the GPU (a 64-bit number there),
# fixed in fill.py. This runs the ways of settling a chart, then the cleanup queue (queue73.sh) that was stopped for it.
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"
echo "starts $(date +%H:%M)"
$PY $R/fill.py eval f2 ar:f1s once rand16 conf16 ltr16 conf64 > runs/fill_f2.log 2>&1; grep -v -i "warn\|pkg_res" runs/fill_f2.log | cut -c1-360
echo "16-pass ways done $(date +%H:%M)"
$PY $R/fill.py eval f2 rand0 conf0 ltr0 seeds=1 > runs/fill_f2_one.log 2>&1; grep "rand0\|conf0\|ltr0\|Error" runs/fill_f2_one.log | cut -c1-360
echo "one-per-pass ways done $(date +%H:%M)"
bash $R/queue73.sh
