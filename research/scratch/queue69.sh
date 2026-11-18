#!/bin/bash
# 2026-11-17 (NOTEBOOK "the sound test"): the floor (a rhythm network that hears nothing), then the four networks writing
# whole charts by themselves. Runs from the cleanup checkout (scratch scripts only; no src change matters to them).
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"
while pgrep -f "queue68.sh" > /dev/null; do sleep 10; done
echo "starts $(date +%H:%M)"
$PY $R/free_run.py mps s_base:base songs=6 seeds=1 > runs/free_run_trial.log 2>&1 && tail -1 runs/free_run_trial.log | cut -c1-260 || { echo "free-run trial FAILED: $(tail -2 runs/free_run_trial.log | cut -c1-300)"; exit 1; }
$PY $R/train_sound.py s_blind blind 6000 > runs/train_s_blind.log 2>&1 && { grep "exact rhythm" runs/train_s_blind.log | grep "^step" | awk 'NR % 3 == 0' | cut -c1-110; grep FINAL runs/train_s_blind.log | cut -c1-260; } || echo "s_blind FAILED: $(tail -2 runs/train_s_blind.log | cut -c1-300)"
echo "s_blind done $(date +%H:%M)"
$PY $R/free_run.py mps s_base:base s_plus:plus s_only:only s_blind:blind > runs/free_run.log 2>&1; cat runs/free_run.log | grep -v -i "warn\|pkg_res" | cut -c1-330
echo "finished $(date +%H:%M)"
