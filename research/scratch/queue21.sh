#!/bin/bash
# After queue20: does b5 get better with standard training hygiene? (it over-fits after 3,000 rounds: validation 2.82 choices per half bar, then worse)
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue20.sh" > /dev/null; do /bin/sleep 20; done
echo "GPU free $(date +%H:%M)"
t() { name=$1; shift; .venv/bin/python -W ignore $S/b6.py tune $name "$@" > runs/${name}_train.log 2>&1; echo "$name ($*): $(grep 'choices per bar' runs/${name}_train.log | sort -t' ' -k9 -n | head -1 | cut -c1-90) $(date +%H:%M)"; }
t b9a 4000 ema=0.999                  # averaged weights only
t b9b 6000 ema=0.999 drop=0.2         # ... and twice the dropout
t b9c 6000 ema=0.999 drop=0.2 d=384   # ... and a network half as wide again
echo "finished $(date +%H:%M)"
