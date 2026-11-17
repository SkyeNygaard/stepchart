#!/bin/bash
# 2026-11-17 (NOTEBOOK "does the rhythm network do better when it hears the music"): b11s's recipe three ways on
# data/bars24hs - as now (control), with the sound added, the sound alone (no timing network). Waits for queue66.
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"
while pgrep -f "queue66.sh" > /dev/null; do sleep 10; done
[ -f data/bars24hs/train.pkl ] || { echo "no data/bars24hs: STOPPED"; exit 1; }
echo "starts $(date +%H:%M)"
$PY $R/train_sound.py s_trial base 60 > runs/train_s_trial.log 2>&1 && grep "FINAL" runs/train_s_trial.log | cut -c1-260 || { echo "trial FAILED: $(tail -2 runs/train_s_trial.log | cut -c1-300)"; exit 1; }
for m in base plus only; do
  $PY $R/train_sound.py s_$m $m 6000 > runs/train_s_$m.log 2>&1 || { echo "s_$m FAILED: $(tail -2 runs/train_s_$m.log | cut -c1-300)"; continue; }
  grep "training charts" runs/train_s_$m.log | cut -c1-160; grep "exact rhythm" runs/train_s_$m.log | grep "^step" | awk 'NR % 3 == 0' | cut -c1-110; grep "FINAL" runs/train_s_$m.log | cut -c1-260; echo "s_$m done $(date +%H:%M)"
done
echo "(b11s itself: $(grep 'exact rhythm' runs/b11s_train.log | tail -1 | cut -c1-100))"
echo "finished $(date +%H:%M)"
