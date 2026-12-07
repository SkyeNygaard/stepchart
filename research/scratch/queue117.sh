#!/bin/bash
# 12-07 (NOTEBOOK "Step 1: Smooth told official DDR's fast-step number by tempo and level", written before it runs).
# f16t = f16 (Smooth) with meta "fill_fine": each chart told a fast-step number drawn from official DDR charts of its tempo
# and level band (fine_reality.py target). No training. The 62 test songs, draws 0-2; Skye's videos, draws 0-2, and f16's
# draws 1-2 beside its draw 0. Then the fast-step tables, bursts, detector and overlap. Nothing here changes runs/meta.json
# or the site. One GPU job at a time; stops below 30 GB free.
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"; export SPLIT=val PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.7 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.0; clean() { grep -v -i "warn\|pkg_res"; }
free() { df -g /System/Volumes/Data | tail -1 | awk '{print $4}'; }
while pgrep -f "fill.py train" > /dev/null || pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null; do sleep 30; done
echo "starts $(date +%H:%M), $(free) GB free"
n=f16t
over() { .venv/bin/python -c "import json,sys; m=json.load(open(sys.argv[1])); print(' '.join(k + '=' + json.dumps(m[k]).replace(' ', '') for k in ('fill','fill_ends','fill_quiet','level_peak','fill_fine') if k in m) + ' fill_refit=null')" $1; }
keep=runs/endtoend_val_keep117.json; cp runs/endtoend_val.json $keep
kept() { tag=$1; mv runs/endtoend_val.json runs/endtoend_val_t2_$tag.json; rm -rf runs/eval_${tag}_val; mv songs_eval runs/eval_${tag}_val; find runs/eval_${tag}_val -name "*.ogg" -delete; echo "$tag done $(date +%H:%M:%S), $(free) GB free"; }
e2e() { tag=$1; shift; $PY src/endtoend.py 62 val keep=true "$@" > runs/e2e_val_$tag.log 2>&1 && kept $tag || { echo "$tag FAILED: $(tail -3 runs/e2e_val_$tag.log | cut -c1-300)"; cp $keep runs/endtoend_val.json; }; }
for k in 0 1 2; do
  [ "$(free)" -ge 30 ] || { echo "under 30 GB free: stopping before ${n}s$k"; break; }
  e2e ${n}s$k seed=$k $(over runs/meta_$n.json)
  if [ $k = 0 ]; then
    d=0; for x in runs/eval_${n}s0_val/*/; do s=$(basename $x); cmp -s "$(ls $x*.sm)" "$(ls runs/eval_f16s0_val/$s/*.sm)" || d=$((d+1)); done
    echo "songs whose file differs from f16 draw 0: $d of $(ls runs/eval_${n}s0_val | wc -l | tr -d ' ')"
    [ $d -gt 0 ] || { echo "the setting changed nothing: stopped"; cp $keep runs/endtoend_val.json; exit 1; }
  fi
done
cp $keep runs/endtoend_val.json
vid() { [ "$(free)" -ge 30 ] || { echo "under 30 GB free: $1 not written"; return; }; VIDEO_OUT=$1 VIDEO_META=$2 VIDEO_SEED=$3 $PY $R/video_marks.py charts > $1.log 2>&1 && echo "$1 done $(date +%H:%M:%S)" || echo "$1 FAILED: $(tail -2 $1.log | cut -c1-300)"; }
vid runs/videos_$n runs/meta_$n.json 0
for k in 1 2; do vid runs/videos_${n}_s$k runs/meta_$n.json $k; vid runs/videos_f16_s$k runs/meta_f16.json $k; done
echo "=== fast steps (closer than a 16th) by tempo and level: human (the same songs' official charts), f16 told 0, f16t told official"
$PY $R/fine_reality.py writers f16 $n 2>&1 | clean
echo "=== spam: steps under a quarter beat apart, and bursts (5+ steps in half a second); videos draw 0"
$PY $R/spam_table.py f14 f16 $n 2>&1 | clean
echo "=== the 62 test songs, scored in one sitting (judge: how well a detector tells our charts from human ones, 0.5 = cannot)"
$PY $R/judge_fair.py val t2_f16s0 t2_f16s1 t2_f16s2 t2_${n}s0 t2_${n}s1 t2_${n}s2 2>&1 | clean | tail -8
echo "finished $(date +%H:%M), $(free) GB free"
