#!/bin/bash
# After queue18: three 5-13 minute training runs of half-bar rhythm model variants, then all of them alone, chained, on validation songs.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue23.sh" > /dev/null; do /bin/sleep 20; done
echo "GPU free $(date +%H:%M)"
for v in "sub 2500" "subplain 2500" "own 4000"; do set -- $v; .venv/bin/python -W ignore $S/b6.py $1 $2 > runs/b6_$1.log 2>&1; echo "$1: $(grep 'choices per bar' runs/b6_$1.log | sort -t' ' -k9 -n | head -1 | cut -c1-90) $(date +%H:%M)"; done
.venv/bin/python -W ignore $S/chain_eval.py mps b5 b5:human b7 critic=cr_dmg 2>&1 | grep -v "level .* of each song" | cut -c1-420
echo "finished $(date +%H:%M)"
