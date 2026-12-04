#!/bin/bash
# 12-04 (NOTEBOOK "f15: Flow told where the song ends, and given loud noise to leave empty", written before it runs).
# Train f15 = Flow's recipe + END (how near the end of the audio each half bar is) + NOISE=0.3 (three in ten made
# stretches without music cut from the loud noise scenes), then score it against Flow (f14) on every complaint. Flow's
# 62-song charts and video charts of 11-21 are reused (nothing that writes them has changed since; checked below on one
# video). Nothing here changes runs/meta.json or the site. One GPU job at a time; copies of song audio deleted as soon as
# a run is scored. Stops below 25 GB free (Skye, 12-04: go ahead below the usual 30).
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"; export SPLIT=val PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.7 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.0; clean() { grep -v -i "warn\|pkg_res"; }
free() { df -g /System/Volumes/Data | tail -1 | awk '{print $4}'; }
while pgrep -f "fill.py train" > /dev/null || pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null; do sleep 30; done
echo "starts $(date +%H:%M), $(free) GB free"
n=f15; sw="LEVEL=1 LOUD=1 BEAT=1 SELF=0.3 END=1 NOISE=0.3"
if ! grep -q "^FINAL $n:" runs/train_$n.log 2>/dev/null; then      # (12-04: restarted while f15 trained on; a finished training is not redone)
  [ "$(free)" -ge 25 ] || { echo "under 25 GB free: $n not started"; exit 1; }
  echo "$n: $sw, from $(date +%H:%M)"
  env $sw WHOLE=1 INSERT=0.5 PEAK=1 QUIET=1 DENS=1 TEMPO=1 GRID=48 LTR=1 POINT=1 WIDE=1 $PY $R/fill.py train $n 12000 > runs/train_$n.log 2>&1 || { echo "$n training FAILED: $(tail -2 runs/train_$n.log | cut -c1-300)"; exit 1; }
fi
[ -f runs/$n/writer.npz ] || cp runs/f14/writer.npz runs/$n/writer.npz      # the same stock and style tables as Flow
[ -f runs/meta_$n.json ] || .venv/bin/python -c "import json; m=json.load(open('runs/meta_f14.json')); m['fill']='$n'; json.dump(m, open('runs/meta_$n.json','w'), indent=1)"
for t in f14 $n; do .venv/bin/python - $t <<'P'
import re, sys
best = None
for l in open(f"runs/train_{sys.argv[1]}.log"):
    m = re.match(r"step (\d+) .*half ([\d.]+)% \(choices ([\d.]+)\).*outside the human's chart left empty ([\d.]+)% \| made stretches without music left empty ([\d.]+)% \| the human's steps left empty by mistake ([\d.]+)%(.*)", l)
    if m and (best is None or float(m[3]) < best[2]): best = [int(m[1]), float(m[2]), float(m[3]), float(m[4]), float(m[5]), float(m[6]), m[7].strip()]
print(f"  {sys.argv[1]} round kept {best[0]}: inside the human's chart {best[1]:.1f}% exact, {best[2]:.2f} choices | outside left empty {best[3]:.1f}% | made stretches left empty {best[4]:.1f}% | the human's steps left empty by mistake {best[5]:.2f}% {best[6]}")
P
done
echo "=== noise: made-up files (drum beat, hiss, and the beat with 20 s of hiss inside), every writer in one sitting"
$PY $R/noise_test.py f14 $n 2>&1 | clean
echo "=== Flow re-made on one video: the same steps as its stored charts of 11-21? (if not, Flow's stored numbers below are not comparable)"
.venv/bin/python -W ignore - <<'P' 2>&1 | clean
import sys, json, pathlib, shutil, numpy as np, torch
sys.path[:0] = ["src", "research/scratch"]
from generate import make, load_arrows
from preview import chart_json
import video_marks as vm
want = "Latto Big Energy"; f = vm.videos()[want]; tmp = pathlib.Path("runs/same_check"); shutil.rmtree(tmp, ignore_errors=True)
meta = json.load(open("runs/meta_f14.json")); dev = torch.device("mps")
info = make(f, title=want, out=str(tmp), meta=meta, arrow=load_arrows(meta["arrows"], dev), dev=dev, seed=0)      # as video_marks.py charts writes it
notes = lambda sm: {c["meter"]: [round(x[0], 3) for x in c["notes"]] for c in chart_json(sm)["charts"]}
a, b = notes(next(pathlib.Path(info["folder"]).glob("*.sm"))), notes(next((pathlib.Path("runs/videos_f14") / want).glob("*.sm")))
print(f"  {want}: {len(a)} levels again, {len(b)} stored; levels with exactly the same steps: {sum(a.get(k) == v for k, v in b.items())} of {len(b)}")
shutil.rmtree(tmp)
P
mkdir -p runs/videos_$n
keep=runs/endtoend_val_keep115.json; cp runs/endtoend_val.json $keep
kept() { tag=$1; mv runs/endtoend_val.json runs/endtoend_val_t2_$tag.json; rm -rf runs/eval_${tag}_val; mv songs_eval runs/eval_${tag}_val; find runs/eval_${tag}_val -name "*.ogg" -delete; echo "$tag done $(date +%H:%M:%S), $(free) GB free"; }
e2e() { tag=$1; shift; $PY src/endtoend.py 62 val keep=true "$@" > runs/e2e_val_$tag.log 2>&1 && kept $tag || { echo "$tag FAILED: $(tail -3 runs/e2e_val_$tag.log | cut -c1-300)"; cp $keep runs/endtoend_val.json; }; }
over() { .venv/bin/python -c "import json,sys; m=json.load(open(sys.argv[1])); print(' '.join(k + '=' + json.dumps(m[k]).replace(' ', '') for k in ('fill','fill_ends','fill_quiet','level_peak')) + ' fill_refit=null')" $1; }
for k in 0 1 2; do
  [ "$(free)" -ge 25 ] || { echo "under 25 GB free: stopping before ${n}s$k"; break; }
  e2e ${n}s$k seed=$k $(over runs/meta_$n.json)
done
cp $keep runs/endtoend_val.json
[ "$(free)" -ge 25 ] && { VIDEO_OUT=runs/videos_$n VIDEO_META=runs/meta_$n.json $PY $R/video_marks.py charts > runs/video_marks_$n.log 2>&1; echo "--- $n on Skye's videos"; grep -A3 "^SUMMARY" runs/video_marks_$n.log; echo "--- f14 (11-21)"; grep -A3 "^SUMMARY" runs/video_marks_f14.log; }
echo "=== the 62 test songs, scored in one sitting (judge: how well a detector tells our charts from human ones, 0.5 = cannot)"
$PY $R/judge_fair.py val t2_f14s0 t2_f14s1 t2_f14s2 t2_${n}s0 t2_${n}s1 t2_${n}s2 2>&1 | clean | tail -8
for t in f14 $n; do for k in 0 1 2; do [ -d runs/eval_${t}s${k}_val ] && echo "${t}s$k, whole-chart critic: $($PY $R/pipe_critic.py keyed c_pipe2 val:runs/eval_${t}s${k}_val 2>&1 | grep 'ranks the human' | cut -c60-200)"; done; done
$PY $R/span_fit.py f14s0 f14s1 f14s2 ${n}s0 ${n}s1 ${n}s2 2>&1 | clean | grep "==\|ends"
NETS="f14 $n" .venv/bin/python - <<'P'
import json, os, numpy as np
K = {"16": "longest run of 16ths", "rest": "rests of 2+ beats", "rep": "bars that repeat an earlier", "fav": "4 favourite"}
print("Hard and Challenge, seed means (human in brackets): longest run of 16ths | rests of 2+ beats per 100 beats | bars repeating an earlier bar % | bars filled by 4 favourite rhythms %")
for n in os.environ["NETS"].split():
    R = [json.load(open(f"runs/endtoend_val_t2_{n}s{k}.json"))["charts"] for k in range(3) if os.path.exists(f"runs/endtoend_val_t2_{n}s{k}.json")]
    if not R: continue
    def m(sub, who="gen"):
        k = next(k for k in R[0][0]["critic"]["gen"] if sub in k); return np.mean([np.nanmean([r["critic"][who].get(k, np.nan) for r in rr if r["slot"] in (3, 4)]) for rr in R])
    print(f"  {n:7s} " + " | ".join(f"{m(s):6.2f} ({m(s, 'human'):.2f})" for s in K.values()) + f" | overlap {np.mean([np.mean([r['f20'] for r in rr]) for rr in R]):.3f}")
P
echo "=== endings on Skye's videos, level 13: seconds from the last step to the end of the audio / steps in the last 10 s"
NETS="f14 $n" .venv/bin/python -W ignore - <<'P' 2>&1 | clean
import sys, os, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
from preview import chart_json
import video_marks as vm
nets = os.environ["NETS"].split(); rows = {n: [] for n in nets}
for d in sorted(pathlib.Path(f"runs/videos_{nets[-1]}").iterdir()):
    if not (vm.FEAT / (d.name + ".npz")).exists(): continue
    T = len(np.load(vm.FEAT / (d.name + ".npz"))["arc"]) / 100; out = []
    for n in nets:
        sm = next((pathlib.Path(f"runs/videos_{n}") / d.name).glob("*.sm"), None) if (pathlib.Path(f"runs/videos_{n}") / d.name).exists() else None
        if sm is None: out.append(None); continue
        t = np.unique([x[0] for x in min(chart_json(sm)["charts"], key=lambda c: abs(c["meter"] - 13))["notes"]]); out.append((T - t.max(), int((t >= T - 10).sum())))
    if None in out: continue
    for n, o in zip(nets, out): rows[n].append(o)
    print(f"  {d.name[:40]:40s} " + " | ".join(f"{n} {o[0]:5.1f} s / {o[1]:3d}" for n, o in zip(nets, out)))
for n in nets:
    a = np.array(rows[n]); print(f"  {n}: {len(a)} videos; last step to the end median {np.median(a[:, 0]):.1f} s (human charts of full songs: 3.9); under 2 s: {int((a[:, 0] < 2).sum())}; over 20 s: {int((a[:, 0] > 20).sum())}; steps in the last 10 s, median {np.median(a[:, 1]):.0f}")
P
echo "=== the break Skye named: Mike D Tiny Desk, 4:30-5:10, steps at level 13; and the whole video"
NETS="f14 $n" .venv/bin/python -W ignore - <<'P' 2>&1 | clean
import sys, os, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
from preview import chart_json
want = "Mike D Tiny Desk Concert"
for tag in os.environ["NETS"].split():
    d = pathlib.Path(f"runs/videos_{tag}") / want; sm = next(d.glob("*.sm"), None) if d.exists() else None
    if sm is None: continue
    t = np.unique([n[0] for n in min(chart_json(sm)["charts"], key=lambda c: abs(c["meter"] - 13))["notes"]])
    print(f"  {tag:6s} in the break: {int(((t >= 270) & (t < 310)).sum()):4d} steps | whole video {len(t)} steps, {len(t) / max(t.max() - t.min(), 1):.2f} a second | in the four later breaks (8:40-10:10, 13:50-15:00, 18:10-18:50): {int((((t >= 520) & (t < 610)) | ((t >= 830) & (t < 900)) | ((t >= 1090) & (t < 1130))).sum())}")
P
echo "=== the same song at another loudness (one video as it is and 10 dB quieter)"
NETS="f14 $n" .venv/bin/python -W ignore - <<'P' 2>&1 | clean
import sys, os, json, pathlib, shutil, subprocess, numpy as np, torch
sys.path[:0] = ["src", "research/scratch"]
from generate import make, load_arrows
from preview import chart_json
src = next(p for p in pathlib.Path("DDRVideos").iterdir() if "mazie" in p.name); tmp = pathlib.Path("runs/level_test"); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir()
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "2", "-ar", "44100", str(tmp / "as is.wav")], check=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "2", "-ar", "44100", "-filter:a", "volume=-10dB", str(tmp / "quieter.wav")], check=True)
dev = torch.device("mps")
for n in os.environ["NETS"].split():
    meta = json.load(open(f"runs/meta_{n}.json")); arrow = load_arrows(meta["arrows"], dev); t = {}
    for v in ("as is", "quieter"):
        info = make(tmp / f"{v}.wav", title="level test", out=str(tmp / f"{n} {v}"), meta=meta, arrow=arrow, dev=dev)
        c = min(chart_json(next(pathlib.Path(info["folder"]).glob("*.sm")))["charts"], key=lambda c: abs(c["meter"] - 13)); t[v] = {round(x[0], 2) for x in c["notes"]}
    print(f"  {n}: level 13, {len(t['as is'])} steps as it is, {len(t['quieter'])} at 10 dB quieter; the same steps: {100 * len(t['as is'] & t['quieter']) / max(len(t['as is'] | t['quieter']), 1):.0f}%")
shutil.rmtree(tmp)
P
echo "finished $(date +%H:%M), $(free) GB free"
