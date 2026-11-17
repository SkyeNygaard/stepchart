#!/bin/bash
# 2026-11-17 (NOTEBOOK "a grid that follows a shifted stretch"): starts by itself when queue62 has ended. The timing
# network's opinion kept for every well-synced song it never trained on (GPU), then the human-chart benchmark of
# follow.py (CPU). src/ is not touched.
cd ~/Programming/ddr-chart-gen
while pgrep -f "queue62.sh" > /dev/null; do sleep 30; done
echo "queue63 starts $(date +%H:%M)"
.venv/bin/python -W ignore research/scratch/follow_bench.py probs mps v3e > runs/follow_probs.log 2>&1 || { echo "probs FAILED: $(tail -2 runs/follow_probs.log | cut -c1-300)"; exit 1; }
tail -1 runs/follow_probs.log; echo "opinions kept $(date +%H:%M)"
.venv/bin/python -W ignore research/scratch/follow_bench.py bench 2>&1 | grep -v -i "warn\|pkg_res"
echo "queue63 finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
