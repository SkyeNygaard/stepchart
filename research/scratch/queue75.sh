#!/bin/bash
# 2026-11-17: takes over from queue74 once its first stage (the 16-pass ways, already running) ends: the follow-up ways
# of fill2.py (no retraining) go before the slow one-per-pass ways and the cleanup queue.
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"
while pgrep -f "fill.py eval f2 ar:f1s" > /dev/null; do sleep 5; done
echo "16-pass ways done $(date +%H:%M)"; grep -v -i "warn\|pkg_res" runs/fill_f2.log | cut -c1-360
if $PY $R/fill2.py f2 prop16 mg16 rev30 rnd30 songs=6 seeds=1 > runs/fill2_try.log 2>&1; then              # a few seconds of every new way, on this device
  $PY $R/fill2.py f2 prop16 mg16 prop64 rev30 rnd30 rev60 rnd60 > runs/fill2_f2.log 2>&1; grep -v -i "warn\|pkg_res" runs/fill2_f2.log | tail -n +2 | cut -c1-360
else echo "fill2 trial FAILED: $(tail -2 runs/fill2_try.log | cut -c1-300)"; fi
echo "follow-up ways done $(date +%H:%M)"
$PY $R/fill.py eval f2 rand0 conf0 ltr0 seeds=1 > runs/fill_f2_one.log 2>&1; grep "rand0\|conf0\|ltr0\|Error" runs/fill_f2_one.log | cut -c1-360
echo "one-per-pass ways done $(date +%H:%M)"
bash $R/queue73.sh
