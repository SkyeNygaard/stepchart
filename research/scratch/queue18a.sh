#!/bin/bash
# After queue18: which of tonight's changes flattened the charts of Skye's own songs, and does stronger dynamics restore the contrast?
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue18.sh" > /dev/null; do /bin/sleep 20; done
echo "GPU free $(date +%H:%M)"
.venv/bin/python -W ignore $S/contrast.py 2>&1 | grep -v "^$" | cut -c1-330
echo "finished $(date +%H:%M)"
