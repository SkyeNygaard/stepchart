# 11-18 (NOTEBOOK "a night queue (queue98)", plans 1-3, rules written before running): slow songs at double tempo;
# 16-bit weights with f6; the arrow network smaller (a5s), trained longer (a5l), and both (a5sl).
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"; export SPLIT=val; clean() { grep -v -i "warn\|pkg_res"; }
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue(8[0-9]|9[0-7])\.sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"

echo "=== plan 1: slow songs"
for v in "now:" "d110:double_below=110 true_bpm=true" "d130:double_below=130 true_bpm=true" "d150:double_below=150 true_bpm=true"; do
  t=${v%%:*}; s=${v#*:}
  $PY $R/slow_songs.py $t $s > runs/slow_$t.log 2>&1 || echo "slow $t FAILED: $(tail -2 runs/slow_$t.log | cut -c1-300)"
  echo "--- $t $(date +%H:%M)"; grep -A9 "^$t: steps per second" runs/slow_$t.log
done

echo "=== plan 2: identity, then 16-bit weights"
keep=runs/endtoend_val_keep98.json; cp runs/endtoend_val.json $keep
kept() { tag=$1; mv runs/endtoend_val.json runs/endtoend_val_t2_$tag.json; rm -rf runs/eval_${tag}_val; mv songs_eval runs/eval_${tag}_val; echo "$tag done $(date +%H:%M:%S)"; }
e2e() { tag=$1; shift; $PY "$@" > runs/e2e_val_$tag.log 2>&1 && kept $tag || { echo "$tag FAILED: $(tail -1 runs/e2e_val_$tag.log | cut -c1-200)"; cp $keep runs/endtoend_val.json; }; }
e2e id98s0 src/endtoend.py 62 val keep=true seed=0
same=0; n=0; for f in runs/eval_lk96s0_val/*/*.sm; do n=$((n+1)); g=runs/eval_id98s0_val/${f#runs/eval_lk96s0_val/}; cmp -s "$f" "$g" && same=$((same+1)); done
echo "identity: $same of $n .sm files the same as lk96s0"
if [ "$same" = "$n" ]; then B=lk96; else B=id98; e2e id98s1 src/endtoend.py 62 val keep=true seed=1; e2e id98s2 src/endtoend.py 62 val keep=true seed=2; fi
echo "comparison: $B"
for k in 0 1 2; do e2e half98s$k $R/e2e_with.py half src/endtoend.py 62 val keep=true seed=$k; done

echo "=== plan 3: arrow networks"
$PY src/arrows.py train --name a5s_try --steps 40 --d 192 --layers 4 > runs/train_a5s_try.log 2>&1 || { echo "arrow trial FAILED: $(tail -2 runs/train_a5s_try.log)"; cp $keep runs/endtoend_val.json; exit 1; }
rm -rf runs/a5s_try
for v in "a5s:--steps 12000 --d 192 --layers 4" "a5l:--steps 24000" "a5sl:--steps 24000 --d 192 --layers 4"; do
  t=${v%%:*}; s=${v#*:}; echo "--- training $t ($s) $(date +%H:%M)"
  $PY src/arrows.py train --name $t $s > runs/train_$t.log 2>&1 || echo "$t training FAILED: $(tail -2 runs/train_$t.log)"
  grep "parameters" runs/train_$t.log; tail -2 runs/$t/log.jsonl | cut -c1-200
  [ -f runs/$t/best.pt ] && for k in 0 1 2; do e2e ${t}98s$k src/endtoend.py 62 val keep=true seed=$k arrows=$t; done
done
cp $keep runs/endtoend_val.json

echo "=== scores"
ARMS="$B half98 a5s98 a5l98 a5sl98"
$PY $R/judge_fair.py val $(for a in $ARMS; do for k in 0 1 2; do [ -f runs/endtoend_val_t2_${a}s$k.json ] && echo -n "t2_${a}s$k "; done; done) 2>&1 | clean | tail -16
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
K = sorted(k for k in first[0]["critic"]["gen"] if arrowish(k) and k in first[0]["critic"]["human"])
for nm, sl in (("up to Medium", (0, 1, 2)), ("Hard up", (3, 4))):
    for k in K:
        v = {m: [np.nanmean([r["critic"]["gen"].get(k, np.nan) for r in R[t] if r["slot"] in sl]) for t in ts] for m, ts in G.items()}
        h = np.nanmean([r["critic"]["human"].get(k, np.nan) for r in first if r["slot"] in sl]); b = v[base]; lo, hi = min(b), max(b)
        flag = lambda xs: "AWAY" if abs(np.mean(xs) - h) > abs(np.mean(b) - h) + (hi - lo) else ""
        print(f"  {nm:12s} {k[:58]:58s} " + " | ".join(" ".join(f"{x:.3f}" for x in xs) + (" " + flag(xs) if m != base else "") for m, xs in v.items()) + f" | {h:.3f}")
P
for t in a4 a5s a5l a5sl; do [ -f runs/$t/log.jsonl ] && echo "$t validation arrow loss, best: $(python3 -c "import json; print(min(json.loads(l)['val_arrow_nats'] for l in open('runs/$t/log.jsonl')))")"; done
echo "finished $(date +%H:%M)"
