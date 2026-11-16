#!/bin/bash
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
rm -rf $S/fl3
find Music -type f \( -name "*These Walls*" -o -name "*06 - Change*" -o -name "*LOYALTY*" -o -name "15. i.mp3" -o -name "*King Kunta*" -o -name "*Alright*" \) | while read f; do
  .venv/bin/python $S/try_song.py "$f" $S/fl3 rhythm=steps 2>&1 | grep -i "traceback\|error" -A 6
done
.venv/bin/python $S/dead_steps.py $S/fl3 2>&1 | grep -v -i "warn\|pkg_res" | cut -c1-260
