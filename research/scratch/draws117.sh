#!/bin/bash
# 12-04 (NOTEBOOK "Which f15 change"): after queue116, writing only (no training): Skye's 24 videos written again by Flow
# and f15 with other draws (VIDEO_SEED 1, 2), and by f15 told the end is far away everywhere; then the breaks table.
# Audio copies deleted as each set is written. One GPU job at a time; stops below 25 GB free.
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"; export PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.7 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.0
free() { df -g /System/Volumes/Data | tail -1 | awk '{print $4}'; }
while pgrep -f "[q]ueue116.sh" > /dev/null || pgrep -f "fill.py train" > /dev/null || pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null; do sleep 30; done
echo "starts $(date +%H:%M), $(free) GB free"
put() { out=runs/videos_$1; shift; [ "$(free)" -ge 25 ] || { echo "under 25 GB free: $out not written"; return; }
  env VIDEO_OUT=$out "$@" > $out.log 2>&1 || echo "$out FAILED: $(tail -2 $out.log | cut -c1-300)"; find $out -name "*.ogg" -delete; find $out -name "play.html" -delete; echo "$out written $(date +%H:%M)"; }
for s in 1 2; do for n in f14 f15; do put ${n}_s$s VIDEO_META=runs/meta_$n.json VIDEO_SEED=$s $PY $R/video_marks.py charts; done; done
put f15_far VIDEO_META=runs/meta_f15.json $PY $R/end_far.py
$PY $R/breaks_table.py f14 f14_s1 f14_s2 f15 f15_s1 f15_s2 f15_far f16 2>&1 | grep -v -i "warn\|pkg_res"
echo "finished $(date +%H:%M), $(free) GB free"
