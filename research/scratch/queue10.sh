#!/bin/bash
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
cp runs/endtoend_test.json $S/endtoend_test_keep.json
.venv/bin/python src/endtoend.py 62 test placer=v3d > runs/e2e_t2_v3d.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_v3d.json; echo "done v3d $(date +%H:%M)"
cp $S/endtoend_test_keep.json runs/endtoend_test.json
rm -rf $S/fl5
find Music -type f \( -name "*ELEMENT*" -o -name "*These Walls*" -o -name "*06 - Change*" -o -name "*LOYALTY*" -o -name "*Tale of 2*" -o -name "15. i.mp3" -o -name "*King Kunta*" -o -name "*Apparently*" -o -name "*Funkorama*" -o -name "*DNA*" \) | while read f; do
  .venv/bin/python $S/try_song.py "$f" $S/fl5 placer=v3d > /dev/null 2>&1
done
echo "done songs $(date +%H:%M)"
