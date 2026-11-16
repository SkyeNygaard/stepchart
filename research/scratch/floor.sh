#!/bin/bash
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
rm -rf $S/fl1 $S/fl0
find Music -type f \( -name "*ELEMENT*" -o -name "*These Walls*" -o -name "*06 - Change*" -o -name "*LOYALTY*" -o -name "*Tale of 2*" -o -name "15. i.mp3" \) | while read f; do
  .venv/bin/python $S/try_song.py "$f" $S/fl1 > /dev/null 2>&1
  .venv/bin/python $S/try_song.py "$f" $S/fl0 dynamics=0 > /dev/null 2>&1
done
echo "with the floor:"; .venv/bin/python $S/dead.py $S/fl1 2>&1 | grep -v -i "warn\|pkg_res" | cut -c1-300
echo "dynamics off:"; .venv/bin/python $S/dead.py $S/fl0 2>&1 | grep -v -i "warn\|pkg_res" | cut -c1-300
