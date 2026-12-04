#!/bin/bash
# 12-04 (NOTEBOOK "f16: the writer told how often the chart puts steps under a quarter beat apart", written before it runs).
# Train f16 = Flow's recipe (f14) + FINE (told per chart how often it steps under a quarter beat apart; told 0 when
# writing), then score it against Flow (the only difference) and f15: the spam measures first, then every check that must
# not get worse. (12-04, 14:20: first started as f15 + FINE; f15 failed its marks, so restarted on Flow before round 1.) Nothing here changes runs/meta.json or the site. One GPU job at a time; stops below 25 GB free (Skye, 12-04: go ahead below the usual 30).
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"; export SPLIT=val PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.7 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.0; clean() { grep -v -i "warn\|pkg_res"; }
free() { df -g /System/Volumes/Data | tail -1 | awk '{print $4}'; }
while pgrep -f "[q]ueue115.sh" > /dev/null || pgrep -f "fill.py train" > /dev/null || pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null; do sleep 30; done
echo "starts $(date +%H:%M), $(free) GB free"
[ -f runs/meta_f15.json ] || { echo "f15 has no runs/meta_f15.json (its training did not finish): not started"; exit 1; }
n=f16; sw="LEVEL=1 LOUD=1 BEAT=1 SELF=0.3 FINE=1"
if [ ! -f runs/$n/writer.npz ]; then
  [ "$(free)" -ge 25 ] || { echo "under 25 GB free: $n not started"; exit 1; }
  echo "$n: $sw, from $(date +%H:%M)"
  env $sw WHOLE=1 INSERT=0.5 PEAK=1 QUIET=1 DENS=1 TEMPO=1 GRID=48 LTR=1 POINT=1 WIDE=1 $PY $R/fill.py train $n 12000 > runs/train_$n.log 2>&1 || { echo "$n training FAILED: $(tail -2 runs/train_$n.log | cut -c1-300)"; exit 1; }
  cp runs/f14/writer.npz runs/$n/writer.npz                     # the same stock and style tables as Flow
  .venv/bin/python -c "import json; m=json.load(open('runs/meta_f14.json')); m['fill']='$n'; json.dump(m, open('runs/meta_$n.json','w'), indent=1)"
fi
for t in f14 $n; do .venv/bin/python - $t <<'P'
import re, sys
best = None
for l in open(f"runs/train_{sys.argv[1]}.log"):
    m = re.match(r"step (\d+) .*half ([\d.]+)% \(choices ([\d.]+)\).*outside the human's chart left empty ([\d.]+)% \| made stretches without music left empty ([\d.]+)% \| the human's steps left empty by mistake ([\d.]+)%(.*)", l)
    if m and (best is None or float(m[3]) < best[2]): best = [int(m[1]), float(m[2]), float(m[3]), float(m[4]), float(m[5]), float(m[6]), m[7].strip()]
print(f"  {sys.argv[1]} round kept {best[0]}: inside the human's chart {best[1]:.1f}% exact, {best[2]:.2f} choices | outside left empty {best[3]:.1f}% | made stretches left empty {best[4]:.1f}% | the human's steps left empty by mistake {best[5]:.2f}% {best[6]}")
P
done
mkdir -p runs/videos_$n
keep=runs/endtoend_val_keep116.json; cp runs/endtoend_val.json $keep
kept() { tag=$1; mv runs/endtoend_val.json runs/endtoend_val_t2_$tag.json; rm -rf runs/eval_${tag}_val; mv songs_eval runs/eval_${tag}_val; find runs/eval_${tag}_val -name "*.ogg" -delete; echo "$tag done $(date +%H:%M:%S), $(free) GB free"; }
e2e() { tag=$1; shift; $PY src/endtoend.py 62 val keep=true "$@" > runs/e2e_val_$tag.log 2>&1 && kept $tag || { echo "$tag FAILED: $(tail -3 runs/e2e_val_$tag.log | cut -c1-300)"; cp $keep runs/endtoend_val.json; }; }
over() { .venv/bin/python -c "import json,sys; m=json.load(open(sys.argv[1])); print(' '.join(k + '=' + json.dumps(m[k]).replace(' ', '') for k in ('fill','fill_ends','fill_quiet','level_peak')) + ' fill_refit=null')" $1; }
for k in 0 1 2; do
  [ "$(free)" -ge 25 ] || { echo "under 25 GB free: stopping before ${n}s$k"; break; }
  e2e ${n}s$k seed=$k $(over runs/meta_$n.json)
done
cp $keep runs/endtoend_val.json
[ "$(free)" -ge 25 ] && { VIDEO_OUT=runs/videos_$n VIDEO_META=runs/meta_$n.json $PY $R/video_marks.py charts > runs/video_marks_$n.log 2>&1; echo "--- $n on Skye's videos"; grep -A3 "^SUMMARY" runs/video_marks_$n.log; }
echo "=== spam: steps under a quarter beat apart, and bursts (5+ steps in half a second)"
$PY $R/spam_table.py f14 f15 $n 2>&1 | clean
echo "=== the 62 test songs, scored in one sitting (judge: how well a detector tells our charts from human ones, 0.5 = cannot)"
$PY $R/judge_fair.py val t2_f14s0 t2_f14s1 t2_f14s2 t2_f15s0 t2_f15s1 t2_f15s2 t2_${n}s0 t2_${n}s1 t2_${n}s2 2>&1 | clean | tail -10
for t in $n; do for k in 0 1 2; do [ -d runs/eval_${t}s${k}_val ] && echo "${t}s$k, whole-chart critic: $($PY $R/pipe_critic.py keyed c_pipe2 val:runs/eval_${t}s${k}_val 2>&1 | grep 'ranks the human' | cut -c60-200)"; done; done
NETS="f14 f15 $n" .venv/bin/python - <<'P'
import json, os, numpy as np
K = {"16": "longest run of 16ths", "rest": "rests of 2+ beats", "rep": "bars that repeat an earlier", "fav": "4 favourite"}
print("Hard and Challenge, seed means (human in brackets): longest run of 16ths | rests of 2+ beats per 100 beats | bars repeating an earlier bar % | bars filled by 4 favourite rhythms % | overlap | steps against the human's, all levels")
for n in os.environ["NETS"].split():
    R = [json.load(open(f"runs/endtoend_val_t2_{n}s{k}.json"))["charts"] for k in range(3) if os.path.exists(f"runs/endtoend_val_t2_{n}s{k}.json")]
    if not R: continue
    def m(sub, who="gen"):
        k = next(k for k in R[0][0]["critic"]["gen"] if sub in k); return np.mean([np.nanmean([r["critic"][who].get(k, np.nan) for r in rr if r["slot"] in (3, 4)]) for rr in R])
    print(f"  {n:7s} " + " | ".join(f"{m(s):6.2f} ({m(s, 'human'):.2f})" for s in K.values()) + f" | {np.mean([np.mean([r['f20'] for r in rr]) for rr in R]):.3f} | {np.mean([np.median([r['n_gen'] / max(r['n_human'], 1) for r in rr]) for rr in R]):.3f}")
P
echo "finished $(date +%H:%M), $(free) GB free"
