# 11-19 (NOTEBOOK "2026-11-19: Skye's list"; plan A = f10d, plan B = writer_push; rules written before running).
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"; export SPLIT=val; clean() { grep -v -i "warn\|pkg_res"; }
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue(8[0-9]|9[0-9]|100)\.sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
keep=runs/endtoend_val_keep101.json; cp runs/endtoend_val.json $keep
kept() { tag=$1; mv runs/endtoend_val.json runs/endtoend_val_t2_$tag.json; rm -rf runs/eval_${tag}_val; mv songs_eval runs/eval_${tag}_val; echo "$tag done $(date +%H:%M:%S)"; }
e2e() { tag=$1; shift; $PY "$@" > runs/e2e_val_$tag.log 2>&1 && kept $tag || { echo "$tag FAILED: $(tail -1 runs/e2e_val_$tag.log | cut -c1-200)"; cp $keep runs/endtoend_val.json; }; }

echo "=== identity: today's code, f9t + a6s, seed 0"
e2e id101s0 src/endtoend.py 62 val keep=true seed=0
same=0; n=0; for f in runs/eval_f9t100s0_val/*/*.sm; do n=$((n+1)); cmp -s "$f" "runs/eval_id101s0_val/${f#runs/eval_f9t100s0_val/}" && same=$((same+1)); done
echo "identity: $same of $n .sm files the same as f9t100s0"; [ "$same" = "$n" ] || { echo "identity FAILED: stopping"; cp $keep runs/endtoend_val.json; exit 1; }

echo "=== plan B: writer_push on f9t $(date +%H:%M)"
for p in 30 60; do for k in 0 1 2; do e2e p${p}f9t101s$k src/endtoend.py 62 val keep=true seed=$k writer_push=0.$p; done; done

echo "=== plan A: f10d training $(date +%H:%M)"
DENS=1 TEMPO=1 GRID=48 LTR=1 POINT=1 WIDE=1 $PY $R/fill.py train f10d 12000 > runs/train_f10d.log 2>&1 || { echo "f10d training FAILED: $(tail -2 runs/train_f10d.log)"; }
grep "training charts of\|^step [0-9]*000 \|FINAL" runs/train_f10d.log | cut -c1-215
if [ -f runs/f10d/best.pt ]; then
  GRID=48 $PY $R/writer_data.py f10d 2>&1 | clean | tail -1
  $PY $R/slow_songs.py f10d fill=f10d > runs/slow_f10d.log 2>&1 || echo "slow f10d FAILED: $(tail -2 runs/slow_f10d.log | cut -c1-300)"
  $PY $R/slow_songs.py f10dp60 fill=f10d writer_push=0.6 > runs/slow_f10dp60.log 2>&1 || echo "slow f10dp60 FAILED: $(tail -2 runs/slow_f10dp60.log | cut -c1-300)"
  for k in 0 1 2; do e2e f10d101s$k src/endtoend.py 62 val keep=true seed=$k fill=f10d; done
  for p in 30 60; do for k in 0 1 2; do e2e p${p}f10d101s$k src/endtoend.py 62 val keep=true seed=$k fill=f10d writer_push=0.$p; done; done
fi
cp $keep runs/endtoend_val.json

echo "=== density by level and tempo (plan A rules a, b)"
$PY - <<'P'
import json, os, sys, pickle, numpy as np
meta = json.load(open("runs/meta.json")); ln = {int(k): v for k, v in meta["level_nps"].items()}
band = lambda b: "under 100" if b < 100 else "100-130" if b < 130 else "130-160" if b < 160 else "160 up"
for tag in ("f9t", "f10d", "f10dp60"):
    if not os.path.exists(f"runs/slow_{tag}.json"): continue
    O = json.load(open(f"runs/slow_{tag}.json"))
    for L in (8, 13, 17):
        o = np.array([r["dens"] * ln[L] for r in O if r["level"] == L]); q = np.percentile(o, [10, 25, 50, 75, 90])
        bm = []
        for b in ("under 100", "100-130", "130-160", "160 up"):
            x = [r["dens"] * ln[L] for r in O if r["level"] == L and band(r["human_bpm"]) == b]
            bm.append(f"{np.median(x):.2f} ({len(x)}, {np.median(x) / ln[L] - 1:+.0%})" if len(x) >= 10 else "-")
        print(f"{tag:8s} level {L}: 10-90th {q[0]:.2f}-{q[4]:.2f} (width {q[4] - q[0]:.2f}), median {q[2]:.2f} (typical {ln[L]:.2f}) | by tempo <100 / 100-130 / 130-160 / 160+: " + " / ".join(bm))
P

echo "=== scores"
ARMS="f9t100 p30f9t101 p60f9t101 f10d101 p30f10d101 p60f10d101"
$PY $R/judge_fair.py val $(for a in $ARMS; do for k in 0 1 2; do [ -f runs/endtoend_val_t2_${a}s$k.json ] && echo -n "t2_${a}s$k "; done; done) 2>&1 | clean | tail -20
for a in $ARMS; do for k in 0 1 2; do [ -d runs/eval_${a}s${k}_val ] && echo "${a}s$k, whole-chart critic: $($PY $R/pipe_critic.py keyed c_pipe2 val:runs/eval_${a}s${k}_val 2>&1 | grep 'ranks the human' | cut -c60-200)"; done; done
ARMS="$ARMS" $PY - <<'P'
import json, os, numpy as np
arms = os.environ["ARMS"].split(); G = {a: [f"{a}s{k}" for k in range(3) if os.path.exists(f"runs/endtoend_val_t2_{a}s{k}.json")] for a in arms}
G = {a: ts for a, ts in G.items() if ts}; R = {t: json.load(open(f"runs/endtoend_val_t2_{t}.json"))["charts"] for ts in G.values() for t in ts}
base = arms[0]; first = R[G[base][0]]
for a, ts in G.items():
    grp = lambda t, sl: np.median([r["n_gen"] / max(r["n_human"], 1) for r in R[t] if r["slot"] in sl])
    print(f"{a}: overlap " + " ".join(f"{np.mean([r['f20'] for r in R[t]]):.3f}" for t in ts) + " | steps per human step, Beginner-Easy / Medium / Hard-Challenge (seed means): " +
          " / ".join(f"{np.mean([grp(t, sl) for t in ts]):.3f}" for sl in ((0, 1), (2,), (3, 4))))
arrowish = lambda k: any(w in k for w in ("arrows", "double", "crossed", "twisted", "same-panel", "jump", "foot", "holds", "back-and-forth", "four different", "jumps and freezes", "freeze", "panel", "Left", "Down", "Up", "Right"))
K = sorted(k for k in first[0]["critic"]["gen"] if k in first[0]["critic"]["human"])
for nm, sl in (("up to Medium", (0, 1, 2)), ("Hard up", (3, 4))):
    for k in K:
        v = {m: [np.nanmean([r["critic"]["gen"].get(k, np.nan) for r in R[t] if r["slot"] in sl]) for t in ts] for m, ts in G.items()}
        h = np.nanmean([r["critic"]["human"].get(k, np.nan) for r in first if r["slot"] in sl]); b = v[base]; lo, hi = min(b), max(b)
        flag = lambda xs: "AWAY" if abs(np.mean(xs) - h) > abs(np.mean(b) - h) + (hi - lo) else ""
        print(f"  {'A' if arrowish(k) else 'R'} {nm:12s} {k[:58]:58s} " + " | ".join(" ".join(f"{x:.3f}" for x in xs) + (" " + flag(xs) if m != base else "") for m, xs in v.items()) + f" | {h:.3f}")
P
echo "finished $(date +%H:%M)"
