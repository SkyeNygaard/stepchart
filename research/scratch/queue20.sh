#!/bin/bash
# After queue19: a rhythm model that is shown further ahead in the song (b8), then where a song's generation time goes.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue19.sh" > /dev/null; do /bin/sleep 20; done
echo "GPU free $(date +%H:%M)"
.venv/bin/python -W ignore $S/b6.py ahead 4000 > runs/b6_ahead.log 2>&1; echo "ahead: $(grep 'choices per bar' runs/b6_ahead.log | sort -t' ' -k9 -n | head -1 | cut -c1-90) $(date +%H:%M)"
.venv/bin/python -W ignore $S/profile_song.py > runs/profile_song.log 2>&1; tail -25 runs/profile_song.log | cut -c1-200
echo "finished $(date +%H:%M)"
