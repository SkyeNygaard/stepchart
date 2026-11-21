#!/bin/bash
# 11-21 (NOTEBOOK "f14 rerun (queue113)", written before it runs). f14 crashed at round 1,000 on 11-20 (practice draw
# with dropout on: the Mac's attention refuses it); fixed in fill.py. Train f14, then queue112's checks for f14 alone,
# scored in one sitting with f10d, f11 and f13. Nothing here changes runs/meta.json or the site. One GPU job at a time.
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"; export SPLIT=val; clean() { grep -v -i "warn\|pkg_res"; }
while pgrep -f "fill.py train" > /dev/null || pgrep -f "queue1(08|09|10|11|12).sh" > /dev/null || pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null; do sleep 30; done
echo "starts $(date +%H:%M)"
[ -f data/bars48w/beat.pkl ] && [ -f data/bars48w/level.pkl ] && [ -f data/nonmusic/stream_beats.npy ] || { echo "the levels or the beat numbers are not there: not started"; exit 1; }
for v in "f14:LEVEL=1 LOUD=1 BEAT=1 SELF=0.3"; do
  n=${v%%:*}; sw="${v#*:} $(cat runs/base_next.txt 2>/dev/null)"
  [ "$(df -g /System/Volumes/Data | tail -1 | awk '{print $4}')" -ge 30 ] || { echo "under 30 GB free: $n not started"; exit 1; }
  echo "$n: $sw, from $(date +%H:%M)"
  env $sw WHOLE=1 INSERT=0.5 PEAK=1 QUIET=1 DENS=1 TEMPO=1 GRID=48 LTR=1 POINT=1 WIDE=1 $PY $R/fill.py train $n 12000 > runs/train_$n.log 2>&1 || { echo "$n training FAILED: $(tail -2 runs/train_$n.log | cut -c1-300)"; exit 1; }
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
keep=runs/endtoend_val_keep112.json; cp runs/endtoend_val.json $keep
kept() { tag=$1; mv runs/endtoend_val.json runs/endtoend_val_t2_$tag.json; rm -rf runs/eval_${tag}_val; mv songs_eval runs/eval_${tag}_val; echo "$tag done $(date +%H:%M:%S)"; }
e2e() { tag=$1; shift; $PY src/endtoend.py 62 val keep=true "$@" > runs/e2e_val_$tag.log 2>&1 && kept $tag || { echo "$tag FAILED: $(tail -3 runs/e2e_val_$tag.log | cut -c1-300)"; cp $keep runs/endtoend_val.json; }; }
over() { .venv/bin/python -c "import json,sys; m=json.load(open(sys.argv[1])); print(' '.join(k + '=' + json.dumps(m[k]).replace(' ', '') for k in ('fill','fill_ends','fill_quiet','level_peak')) + ' fill_refit=null')" $1; }
NETS=""
for n in f14; do
  [ -f runs/$n/best.pt ] && [ -f runs/$n/writer.npz ] || { echo "$n: no trained network, left out"; continue; }
  [ "$(df -g /System/Volumes/Data | tail -1 | awk '{print $4}')" -ge 30 ] || { echo "under 30 GB free: stopping before $n"; break; }
  NETS="$NETS $n"
  for k in 0 1 2; do e2e ${n}s$k seed=$k $(over runs/meta_$n.json); done
  VIDEO_OUT=runs/videos_$n VIDEO_META=runs/meta_$n.json $PY $R/video_marks.py charts > runs/video_marks_$n.log 2>&1; echo "--- $n on Skye's videos"; grep -A3 "^SUMMARY" runs/video_marks_$n.log
done
cp $keep runs/endtoend_val.json
echo "=== the 62 test songs, every writer scored in one sitting"
TAGS="t2_dwn0 t2_dwn1 t2_dwn2 t2_g6a t2_g6b t2_g6c t2_now107s0 t2_now107s1 t2_now107s2 t2_f11s0 t2_f11s1 t2_f11s2 t2_f13s0 t2_f13s1 t2_f13s2"
for n in $NETS; do for k in 0 1 2; do [ -f runs/endtoend_val_t2_${n}s$k.json ] && TAGS="$TAGS t2_${n}s$k"; done; done
$PY $R/judge_fair.py val $TAGS 2>&1 | clean | tail -26
for n in $NETS; do for k in 0 1 2; do [ -d runs/eval_${n}s${k}_val ] && echo "${n}s$k, whole-chart critic: $($PY $R/pipe_critic.py keyed c_pipe2 val:runs/eval_${n}s${k}_val 2>&1 | grep 'ranks the human' | cut -c60-200)"; done; done
$PY $R/span_fit.py now107s0 f11s0 f13s0 $(for n in $NETS; do echo ${n}s0; done) 2>&1 | clean
NETS="$NETS" .venv/bin/python - <<'P'
import json, os, numpy as np
nets = ["now107", "f11", "f13"] + os.environ["NETS"].split(); tag = lambda n, k: f"{n}s{k}"
K = {"16": "longest run of 16ths", "rest": "rests of 2+ beats", "rep": "bars that repeat an earlier", "fav": "4 favourite"}
print("Hard and Challenge, seed means (human in brackets): longest run of 16ths | rests of 2+ beats per 100 beats | bars repeating an earlier bar % | bars filled by 4 favourite rhythms %")
for n in nets:
    R = [json.load(open(f"runs/endtoend_val_t2_{tag(n, k)}.json"))["charts"] for k in range(3) if os.path.exists(f"runs/endtoend_val_t2_{tag(n, k)}.json")]
    if not R: continue
    def m(sub, who="gen"):
        k = next(k for k in R[0][0]["critic"]["gen"] if sub in k); return np.mean([np.nanmean([r["critic"][who].get(k, np.nan) for r in rr if r["slot"] in (3, 4)]) for rr in R])
    print(f"  {n:7s} " + " | ".join(f"{m(s):6.2f} ({m(s, 'human'):.2f})" for s in K.values()) + f" | overlap {np.mean([np.mean([r['f20'] for r in rr]) for rr in R]):.3f}")
P
echo "=== f13: is the song written the same at another loudness? (one video as it is and 10 dB quieter; f11 beside it)"
.venv/bin/python -W ignore - <<'P' 2>&1 | grep -v -i "warn\|pkg_res"
import sys, json, pathlib, shutil, subprocess, numpy as np, torch
sys.path[:0] = ["src", "research/scratch"]
from generate import make, load_arrows
from preview import chart_json
src = next(p for p in pathlib.Path("DDRVideos").iterdir() if "mazie" in p.name); tmp = pathlib.Path("runs/level_test"); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir()
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "2", "-ar", "44100", str(tmp / "as is.wav")], check=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "2", "-ar", "44100", "-filter:a", "volume=-10dB", str(tmp / "quieter.wav")], check=True)
dev = torch.device("mps")
for n in ("f13", "f14"):
    if not pathlib.Path(f"runs/{n}/writer.npz").exists(): continue
    meta = json.load(open(f"runs/meta_{n}.json")); arrow = load_arrows(meta["arrows"], dev); t = {}
    for v in ("as is", "quieter"):
        info = make(tmp / f"{v}.wav", title="level test", out=str(tmp / f"{n} {v}"), meta=meta, arrow=arrow, dev=dev)
        c = min(chart_json(next(pathlib.Path(info["folder"]).glob("*.sm")))["charts"], key=lambda c: abs(c["meter"] - 13)); t[v] = {round(x[0], 2) for x in c["notes"]}
    print(f"  {n}: level 13, {len(t['as is'])} steps as it is, {len(t['quieter'])} at 10 dB quieter; the same steps: {100 * len(t['as is'] & t['quieter']) / max(len(t['as is'] | t['quieter']), 1):.0f}%")
shutil.rmtree(tmp)
P
if false; then
  echo "=== f13: the beat finder's sureness told and not told (Skye's videos)"
  .venv/bin/python -c "import json; m=json.load(open('runs/meta_f13.json')); json.dump(dict(m, fill_beat=False), open('runs/meta_f13_nobeat.json','w'), indent=1)"
  VIDEO_OUT=runs/videos_f13_nobeat VIDEO_META=runs/meta_f13_nobeat.json $PY $R/video_marks.py charts > runs/video_marks_f13_nobeat.log 2>&1; grep -A3 "^SUMMARY" runs/video_marks_f13_nobeat.log
fi
echo "=== endings on Skye's videos, level 13: seconds from the last step to the end of the audio, steps in the last 10 s"
NETS="$NETS" .venv/bin/python -W ignore - <<'P' 2>&1 | grep -v -i "warn\|pkg_res"
import sys, os, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
from preview import chart_json
import video_marks as vm
folders = [("Today's", "runs/videos"), ("f11", "runs/videos_f11"), ("f13", "runs/videos_f13")] + [(n, f"runs/videos_{n}") for n in os.environ["NETS"].split()]
for want in ("Jay Z Kanye", "Harry Styles Satellite", "Latto Big Energy"):
    z = np.load(vm.FEAT / (want + ".npz")); T = len(z["arc"]) / 100; out = []
    for tag, f in folders:
        sm = next((pathlib.Path(f) / want).glob("*.sm"), None) if (pathlib.Path(f) / want).exists() else None
        if sm is None: continue
        t = np.unique([n[0] for n in min(chart_json(sm)["charts"], key=lambda c: abs(c["meter"] - 13))["notes"]]); out.append(f"{tag} {T - t.max():.1f} s / {int((t >= T - 10).sum())}")
    print(f"  {want}: " + " | ".join(out))
P
echo "=== the break Skye named: Mike D Tiny Desk, 4:30-5:10 (the beat finder marks no beat there), steps at level 13; and the whole video"
NETS="$NETS" .venv/bin/python -W ignore - <<'P' 2>&1 | grep -v -i "warn\|pkg_res"
import sys, os, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
from preview import chart_json
want = "Mike D Tiny Desk Concert"
for tag, f in [("Today's", "runs/videos"), ("f11", "runs/videos_f11"), ("f13, beat not told", "runs/videos_f13_nobeat"), ("f13", "runs/videos_f13")] + [(n, f"runs/videos_{n}") for n in os.environ["NETS"].split()]:
    d = pathlib.Path(f) / want; sm = next(d.glob("*.sm"), None) if d.exists() else None
    if sm is None: continue
    t = np.unique([n[0] for n in min(chart_json(sm)["charts"], key=lambda c: abs(c["meter"] - 13))["notes"]])
    print(f"  {tag:20s} in the break: {int(((t >= 270) & (t < 310)).sum()):4d} steps | whole video {len(t)} steps, {len(t) / max(t.max() - t.min(), 1):.2f} a second | in the four later breaks (8:40-10:10, 13:50-15:00, 18:10-18:50): {int((((t >= 520) & (t < 610)) | ((t >= 830) & (t < 900)) | ((t >= 1090) & (t < 1130))).sum())}")
P
for d in runs/eval_f11s?_val $(for n in $NETS; do echo runs/eval_${n}s?_val; done); do find $d -name "*.ogg" -delete 2>/dev/null; done
echo "finished $(date +%H:%M)"
