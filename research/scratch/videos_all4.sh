#!/bin/bash
# 12-03: Skye's videos rewritten by each of the site's four writers with today's settings (runs/vid1203/<id>), one after
# another on the GPU, for the comparison of the writers. Stops below 30 GB free.
cd "$(dirname "$0")/../.."
PY=.venv/bin/python; R=research/scratch
for pair in "f10d runs/meta.json" "f11 runs/meta_f11.json" "f13 runs/meta_f13.json" "f14 runs/meta_f14.json"; do
  set -- $pair
  free=$(df -g /System/Volumes/Data | tail -1 | awk '{print $4}'); [ "$free" -lt 30 ] && { echo "stop: $free GB free"; exit 1; }
  echo "--- $1 $(date +%H:%M:%S)"
  VIDEO_OUT=runs/vid1203/$1 VIDEO_META=$2 PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.7 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.0 $PY $R/video_marks.py charts > runs/vid1203_$1.log 2>&1 || { echo "failed $1"; tail -5 runs/vid1203_$1.log; exit 1; }
  grep -A3 "^SUMMARY" runs/vid1203_$1.log
done
echo "all done $(date +%H:%M:%S)"
