#!/bin/bash
# 11-20 (NOTEBOOK "f11": pass marks 1-8, written before the training). Runs when f11's training has finished: reads marks
# 1-4 off the training log at the round kept; only if all four hold, writes charts with f11 (runs/meta_f11.json: the whole
# song, no second try, plain draw) and counts marks 5-8. Scored in one sitting with the old pipeline (dwn), f6 of 6:50 pm
# on 11-17 (g6) and f10d today (now107). Nothing here changes runs/meta.json or the site.
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"; export SPLIT=val; clean() { grep -v -i "warn\|pkg_res"; }
while pgrep -f "fill.py train f11" > /dev/null || pgrep -f "queue108.sh" > /dev/null; do sleep 20; done
echo "starts $(date +%H:%M)"
grep -q "^FINAL f11" runs/train_f11.log || { echo "training did not finish: $(tail -2 runs/train_f11.log | cut -c1-300)"; exit 1; }
$PY - <<'P' || exit 1
import re, sys
best = None
for l in open("runs/train_f11.log"):
    m = re.match(r"step (\d+) .*half ([\d.]+)% \(choices ([\d.]+)\).*outside the human's chart left empty ([\d.]+)% \| made stretches without music left empty ([\d.]+)% \| the human's steps left empty by mistake ([\d.]+)%", l)
    if m and (best is None or float(m[3]) < best[2]): best = [int(m[1]), float(m[2]), float(m[3]), float(m[4]), float(m[5]), float(m[6])]
step, exact, choices, outside, made, mistake = best
marks = [("1 rhythm skill: no more than 2.65 choices inside the human's chart (f10d 2.60)", choices <= 2.65, f"{choices:.2f} ({exact:.1f}% exact)"),
         ("2 made stretches without music left empty, at least 90%", made >= 90, f"{made:.1f}%"),
         ("3 outside the human's chart left empty, at least 80%", outside >= 80, f"{outside:.1f}%"),
         ("4 the human's steps left empty by mistake, no more than 2.7% (f10d 2.17)", mistake <= 2.7, f"{mistake:.2f}%")]
print(f"round kept: {step}")
for name, ok, val in marks: print(f"  mark {name}: {'PASS' if ok else 'FAIL'} - {val}")
sys.exit(0 if all(ok for _, ok, _ in marks) else 1)
P
cp runs/f10d/writer.npz runs/f11/writer.npz      # the rhythm stock and style tables: the same stock and training charts as f10d (research/scratch/writer_data.py made f10d's)
keep=runs/endtoend_val_keep109.json; cp runs/endtoend_val.json $keep
LP=$(.venv/bin/python -c "import json; print(json.dumps(json.load(open('runs/meta_f11.json'))['level_peak']))")
kept() { tag=$1; mv runs/endtoend_val.json runs/endtoend_val_t2_$tag.json; rm -rf runs/eval_${tag}_val; mv songs_eval runs/eval_${tag}_val; echo "$tag done $(date +%H:%M:%S)"; }
e2e() { tag=$1; shift; $PY src/endtoend.py 62 val keep=true "$@" > runs/e2e_val_$tag.log 2>&1 && kept $tag || { echo "$tag FAILED: $(tail -3 runs/e2e_val_$tag.log | cut -c1-300)"; cp $keep runs/endtoend_val.json; }; }
for k in 0 1 2; do e2e f11s$k seed=$k fill=f11 fill_ends=song fill_refit=null fill_quiet=0.5 "level_peak=$LP"; done
cp $keep runs/endtoend_val.json
echo "=== marks 5 and 6: the 62 test songs"
$PY $R/judge_fair.py val t2_dwn0 t2_dwn1 t2_dwn2 t2_g6a t2_g6b t2_g6c t2_now107s0 t2_now107s1 t2_now107s2 t2_f11s0 t2_f11s1 t2_f11s2 2>&1 | clean | tail -13
for k in 0 1 2; do [ -d runs/eval_f11s${k}_val ] && echo "f11s$k, whole-chart critic: $($PY $R/pipe_critic.py keyed c_pipe2 val:runs/eval_f11s${k}_val 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
$PY $R/span_fit.py dwn0 now107s0 f11s0 f11s1 f11s2 2>&1 | clean
$PY $R/quiet_fifth.py now107s0 f11s0 2>&1 | clean | tail -4
echo "=== mark 7: Skye's 23 videos, f11 as it would ship"
VIDEO_OUT=runs/videos_f11 VIDEO_META=runs/meta_f11.json $PY $R/video_marks.py charts > runs/video_marks_f11.log 2>&1; grep -A3 "^SUMMARY" runs/video_marks_f11.log
echo "--- f10d today, the same videos"; $PY $R/video_marks.py charts 2>&1 | clean | grep -A3 "^SUMMARY"
echo "=== mark 8: are the told numbers obeyed? (the same videos; the busiest 2 s asked 30% lower; a quiet share of 0.1 asked instead of 0.5)"
.venv/bin/python - <<'P'
import json
m = json.load(open("runs/meta_f11.json"))
json.dump(dict(m, level_peak={k: round(v * 0.7, 2) for k, v in m["level_peak"].items()}), open("runs/meta_f11_peak70.json", "w"), indent=1)
json.dump(dict(m, fill_quiet=0.1), open("runs/meta_f11_quiet10.json", "w"), indent=1)
P
for v in peak70 quiet10; do VIDEO_OUT=runs/videos_f11_$v VIDEO_META=runs/meta_f11_$v.json $PY $R/video_marks.py charts > runs/video_marks_f11_$v.log 2>&1; grep -A3 "^SUMMARY" runs/video_marks_f11_$v.log; done
echo "finished $(date +%H:%M)"
