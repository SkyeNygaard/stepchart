#!/bin/bash
# 11-20 (NOTEBOOK "f13 and f14", written before they run). After the lean runs (queue110): f13 = the base recipe with
# levelled sound and the beat finder's sureness; f14 = f13 with own-writing practice. The base: f11's recipe, plus the
# switches in runs/base_next.txt if that file exists when a run starts (e.g. "LEAN=1"). One GPU job at a time.
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"
while pgrep -f "fill.py train" > /dev/null || pgrep -f "queue1(08|09|10).sh" > /dev/null || pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null; do sleep 20; done
echo "starts $(date +%H:%M)"
[ -f data/bars48w/beat.pkl ] && [ -f data/bars48w/level.pkl ] && [ -f data/nonmusic/stream_beats.npy ] || { echo "the levels or the beat numbers are not there: not started"; exit 1; }
for v in "f13:LEVEL=1 LOUD=1 BEAT=1" "f14:LEVEL=1 LOUD=1 BEAT=1 SELF=0.3"; do
  n=${v%%:*}; sw="${v#*:} $(cat runs/base_next.txt 2>/dev/null)"
  [ "$(df -g /System/Volumes/Data | tail -1 | awk '{print $4}')" -ge 30 ] || { echo "under 30 GB free: $n not started"; exit 1; }
  echo "$n: $sw, from $(date +%H:%M)"
  env $sw WHOLE=1 INSERT=0.5 PEAK=1 QUIET=1 DENS=1 TEMPO=1 GRID=48 LTR=1 POINT=1 WIDE=1 $PY $R/fill.py train $n 12000 > runs/train_$n.log 2>&1 || { echo "$n training FAILED: $(tail -2 runs/train_$n.log | cut -c1-300)"; continue; }
  .venv/bin/python - $n "$sw" <<'P'
import sys, pickle, numpy as np
n, sw = sys.argv[1], sys.argv[2]; d = dict(np.load("runs/f10d/writer.npz"))      # the same stock and style tables as f10d and f11
np.savez(f"runs/{n}/writer.npz", **d, lean=np.int64("LEAN=1" in sw), two=np.int64("TWO=1" in sw), beat=np.int64(1), level=np.float64(pickle.load(open("data/bars48w/level.pkl", "rb"))["ref"]))
P
  .venv/bin/python - $n <<'P'
import re, sys
best = None
for l in open(f"runs/train_{sys.argv[1]}.log"):
    m = re.match(r"step (\d+) .*half ([\d.]+)% \(choices ([\d.]+)\).*outside the human's chart left empty ([\d.]+)% \| made stretches without music left empty ([\d.]+)% \| the human's steps left empty by mistake ([\d.]+)%", l)
    if m and (best is None or float(m[3]) < best[2]): best = [int(m[1]), float(m[2]), float(m[3]), float(m[4]), float(m[5]), float(m[6])]
print(f"  {sys.argv[1]} round kept {best[0]}: inside the human's chart {best[1]:.1f}% exact, {best[2]:.2f} choices | outside left empty {best[3]:.1f}% | made stretches left empty {best[4]:.1f}% | the human's steps left empty by mistake {best[5]:.2f}%")
P
done
echo "finished $(date +%H:%M)"
