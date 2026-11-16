#!/bin/bash
# Final settings for the morning (tonight's four changes + dynamics 2.0): new blind pairs, the whole library again, its statistics.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
rm -rf songs/Blind\ 0[1-6] songs/blind_key.json
.venv/bin/python -W ignore src/blindtest.py make songs=6 levels=6,10 > runs/blind_make.log 2>&1; echo "blind pairs: $(tail -1 runs/blind_make.log | cut -c1-60) $(date +%H:%M)"
bash $S/rebuild12.sh; echo "library rebuilt $(date +%H:%M)"
for f in lib15 dead stamina2; do .venv/bin/python -W ignore $S/$f.py > $S/lib_after17_$f.txt 2>&1; done
echo "finished $(date +%H:%M)"
