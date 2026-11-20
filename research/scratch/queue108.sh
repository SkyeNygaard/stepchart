#!/bin/bash
# 11-20 (NOTEBOOK "f11: the writer trained on whole songs, with made stretches without music and two more told numbers";
# pass marks written before it runs). f10d's recipe exactly, plus WHOLE, INSERT, PEAK, QUIET. Waits for every job of the project.
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)" > runs/queue108.log
[ "$(df -g /System/Volumes/Data | tail -1 | awk '{print $4}')" -ge 30 ] || { echo "under 30 GB free: not started" >> runs/queue108.log; exit 1; }
WHOLE=1 INSERT=0.5 PEAK=1 QUIET=1 DENS=1 TEMPO=1 GRID=48 LTR=1 POINT=1 WIDE=1 $PY $R/fill.py train f11 12000 > runs/train_f11.log 2>&1 || echo "f11 training FAILED: $(tail -2 runs/train_f11.log)" >> runs/queue108.log
echo "finished $(date +%H:%M)" >> runs/queue108.log
