#!/bin/bash
# After queue32: the half-bar model alone on validation charts with its two halves pointed at one earlier bar (chain_twins.py)
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue3[12].sh" > /dev/null; do /bin/sleep 20; done
.venv/bin/python -W ignore $S/chain_twins.py mps 2>&1 | grep -v "level .* of each song" | cut -c1-520
echo "finished $(date +%H:%M)"
