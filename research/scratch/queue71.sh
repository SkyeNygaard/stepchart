#!/bin/bash
# 2026-11-17 (NOTEBOOK "Plan: the merged rhythm network, a pilot"): a rhythm network that hears the song itself and no
# timing network (train_fine.py), with the second job (f1s); written whole charts scored against base (free_run.py); the
# one-job arm (f1) only if f1s comes within 0.01 of base. Waits for queue70. Scratch scripts only; src is not touched.
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"
while pgrep -f "queue70.sh" > /dev/null; do sleep 10; done
echo "starts $(date +%H:%M)"
$PY $R/train_fine.py f1s_try 0.5 300 > runs/train_f1s_try.log 2>&1 || { echo "trial FAILED: $(tail -2 runs/train_f1s_try.log | cut -c1-300)"; exit 1; }
grep "second job\|^step 300\|HEARING" runs/train_f1s_try.log | cut -c1-300
sps=$(grep "^step 300" runs/train_f1s_try.log | sed 's/.*| \([0-9.]*\) s\/step.*/\1/')
awk -v s="$sps" 'BEGIN { exit !(s + 0 > 0 && s + 0 <= 0.5) }' || { echo "STOPPED: $sps s a step - 6,000 steps would pass 50 min"; exit 1; }
rm -rf runs/f1s_try
arm() { $PY $R/train_fine.py $1 $2 6000 > runs/train_$1.log 2>&1 || { echo "$1 FAILED: $(tail -2 runs/train_$1.log | cut -c1-300)"; return 1; }
        grep "^step" runs/train_$1.log | awk 'NR % 3 == 0' | cut -c1-110; grep "second job" runs/train_$1.log | tail -2; grep "FINAL\|HEARING" runs/train_$1.log | cut -c1-330; echo "$1 trained $(date +%H:%M)"; }
arm f1s 0.5 || exit 1
$PY $R/free_run.py mps s_base:base f1s:fine > runs/free_run_f1s.log 2>&1; grep -v -i "warn\|pkg_res" runs/free_run_f1s.log | cut -c1-330
a=$(grep "f1s:fine" runs/free_run_f1s.log | awk '{print $3}')
if awk -v a="$a" 'BEGIN { exit !(a + 0 >= 0.694) }'; then
  echo "f1s at $a, within 0.01 of base: the one-job arm runs"
  arm f1 0 && { $PY $R/free_run.py mps f1:fine > runs/free_run_f1.log 2>&1; grep "f1:fine" runs/free_run_f1.log | cut -c1-330; }
else
  echo "f1s at $a, under 0.694: the one-job arm is not run"
fi
echo "finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
