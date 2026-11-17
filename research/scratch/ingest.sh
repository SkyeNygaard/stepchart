#!/bin/bash
# New packs into the training records (may be run again as more packs arrive): the index rebuilt and decorated
# (src/index.py, src/quality.py), every field of every earlier record compared, beats for the new songs, separated parts
# for the rap songs. Needs patch_variety.py applied, and nothing else on the GPU.
cd ~/Programming/ddr-chart-gen
R=research/scratch
# ingest.sh index: the index part only; ingest.sh rest: beats and separated parts; no argument: both
if [ "$1" != "rest" ]; then
stamp=$(date +%H%M); cp data/index.pkl data/index_before_variety_$stamp.pkl
echo "ingest starts $(date +%H:%M)"
.venv/bin/python -W ignore src/index.py > runs/index_variety.log 2>&1 || { echo "index FAILED: $(tail -2 runs/index_variety.log)"; exit 1; }
tail -1 runs/index_variety.log
.venv/bin/python -W ignore src/quality.py > runs/quality_variety.log 2>&1 || { echo "quality FAILED: $(tail -2 runs/quality_variety.log)"; exit 1; }
.venv/bin/python -W ignore $R/index_cmp.py data/index_before_variety_$stamp.pkl || { echo "STOPPED: earlier records changed"; exit 1; }
grep -A60 "fan-made DDR mixes, graded" runs/quality_variety.log | grep "pack " | awk '{print $2, $3, $4, $5, $6, $7, $8, $9}' | tr -d ':' > runs/variety_grades.txt
grep "graded automatically\|test songs" runs/quality_variety.log
.venv/bin/python -W ignore $R/kinds.py | tail -5
fi
[ "$1" = "index" ] && exit 0
.venv/bin/python -W ignore src/beats.py mps > runs/beats_variety.log 2>&1 || { echo "beats FAILED: $(tail -2 runs/beats_variety.log)"; exit 1; }
echo "beats: $(head -1 runs/beats_variety.log), failures $(grep -c FAILED runs/beats_variety.log) ($(date +%H:%M))"
.venv/bin/python -W ignore $R/rap_stems.py mps > runs/rap_stems.log 2>&1 || { echo "stems FAILED: $(tail -2 runs/rap_stems.log)"; exit 1; }
echo "separated parts: $(head -1 runs/rap_stems.log), failures $(grep -c FAILED runs/rap_stems.log) ($(date +%H:%M))"
echo "finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
