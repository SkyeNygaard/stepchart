#!/bin/bash
# 11-20: what f13 needs first, on the processor: the beat finder over every training song (prep_beats_all.py, running),
# then its sureness per chart and half bar (prep_beatfeat.py); then queue111 is started (it waits for the GPU itself).
cd ~/Programming/ddr-chart-gen
until grep -q "^done" runs/prep_beats_all.log; do sleep 30; done
echo "beat finder done $(date +%H:%M); failed songs: $(grep -c FAILED runs/prep_beats_all.log)"
.venv/bin/python -W ignore research/scratch/prep_beatfeat.py 2>&1 | grep -v -i "warn\|pkg_res" | tail -1
nohup bash research/scratch/queue111.sh > runs/queue111.log 2>&1 &
echo "queue111 started $(date +%H:%M)"
