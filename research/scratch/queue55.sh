#!/bin/bash
# After the arrow benchmark (queue54): train timing model v4 (the level told at the end; v4.py), continuing from v3e's
# weights with v3e's own examples. 8,000 rounds, about 45 minutes; the validation score prints every 1,000.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue54.sh" > /dev/null; do /bin/sleep 10; done
echo "training starts $(date +%H:%M)"
.venv/bin/python -W ignore $S/v4.py train 8000 v4 > runs/v4_train.log 2>&1 || { echo "training FAILED: $(tail -3 runs/v4_train.log | cut -c1-300)"; exit 1; }
grep "^==" runs/v4_train.log | cut -c1-120
echo "v3e for comparison (same validation songs, its own log):"; grep "^==" runs/v3e_train.log | cut -c1-120
echo "finished $(date +%H:%M)"
