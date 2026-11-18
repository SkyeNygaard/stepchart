# 11-18 1:45 pm (NOTEBOOK "Plan 4: tell the writer the tempo (f8)", "Plan 5: ... a6s"; rules written before running).
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"; export SPLIT=val; clean() { grep -v -i "warn\|pkg_res"; }
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue(8[0-9]|9[0-8])\.sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
keep=runs/endtoend_val_keep99.json; cp runs/endtoend_val.json $keep
kept() { tag=$1; mv runs/endtoend_val.json runs/endtoend_val_t2_$tag.json; rm -rf runs/eval_${tag}_val; mv songs_eval runs/eval_${tag}_val; echo "$tag done $(date +%H:%M:%S)"; }
e2e() { tag=$1; shift; $PY "$@" > runs/e2e_val_$tag.log 2>&1 && kept $tag || { echo "$tag FAILED: $(tail -1 runs/e2e_val_$tag.log | cut -c1-200)"; cp $keep runs/endtoend_val.json; }; }

echo "=== identity: today's code, f6 + a5l, seed 0"
e2e id99s0 src/endtoend.py 62 val keep=true seed=0
same=0; n=0; for f in runs/eval_a5l98s0_val/*/*.sm; do n=$((n+1)); cmp -s "$f" "runs/eval_id99s0_val/${f#runs/eval_a5l98s0_val/}" && same=$((same+1)); done
echo "identity: $same of $n .sm files the same as a5l98s0"; [ "$same" = "$n" ] || { echo "identity FAILED: stopping"; cp $keep runs/endtoend_val.json; exit 1; }

echo "=== plan 4: f8 training $(date +%H:%M)"
TEMPO=1 LTR=1 POINT=1 WIDE=1 $PY $R/fill.py train f8 12000 > runs/train_f8.log 2>&1 || { echo "training FAILED: $(tail -2 runs/train_f8.log)"; cp $keep runs/endtoend_val.json; exit 1; }
grep "training charts of\|^step [0-9]*000 \|FINAL" runs/train_f8.log | cut -c1-215
$PY $R/writer_data.py f8 2>&1 | clean | tail -1
$PY $R/slow_songs.py f8 fill=f8 > runs/slow_f8.log 2>&1 || echo "slow f8 FAILED: $(tail -2 runs/slow_f8.log | cut -c1-300)"
grep -A9 "^f8: steps per second" runs/slow_f8.log
for k in 0 1 2; do e2e f899s$k src/endtoend.py 62 val keep=true seed=$k fill=f8; done

echo "=== plan 5: a6s training $(date +%H:%M)"
$PY src/arrows.py train --name a6s --steps 48000 --d 192 --layers 4 > runs/train_a6s.log 2>&1 || echo "a6s training FAILED: $(tail -2 runs/train_a6s.log)"
tail -1 runs/a6s/log.jsonl | cut -c1-200
[ -f runs/a6s/best.pt ] && for k in 0 1 2; do e2e a6s99s$k src/endtoend.py 62 val keep=true seed=$k arrows=a6s; done
cp $keep runs/endtoend_val.json

echo "=== scores"
ARMS="a5l98 f899 a6s99"
$PY $R/judge_fair.py val $(for a in $ARMS; do for k in 0 1 2; do [ -f runs/endtoend_val_t2_${a}s$k.json ] && echo -n "t2_${a}s$k "; done; done) 2>&1 | clean | tail -10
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
echo "a6s validation arrow loss, best: $(python3 -c "import json; print(min(json.loads(l)['val_arrow_nats'] for l in open('runs/a6s/log.jsonl')))" 2>/dev/null) (a5l 1.0423)"
echo "finished $(date +%H:%M)"
