#!/bin/bash
# After queue41: "a little extra for the rhythm from 1, 2, 4 or 8 bars back" - how large for human repeat rates? (model alone)
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue39.sh|scratchpad/queue40.sh|scratchpad/queue41.sh" > /dev/null; do /bin/sleep 20; done
.venv/bin/python -W ignore $S/again.py mps 0 0.5 1.0 1.5 2>&1 | grep -v "level .* of each song" | cut -c1-420
echo "finished $(date +%H:%M)"
