# 11-20 ~9:55 am (NOTEBOOK "f10d put on the site"; rules written before running). Run with bash (queue106 slipped under sh: echo -n).
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"; export SPLIT=val; clean() { grep -v -i "warn\|pkg_res"; }
echo "starts $(date +%H:%M)"
keep=runs/endtoend_val_keep107.json; cp runs/endtoend_val.json $keep
kept() { tag=$1; mv runs/endtoend_val.json runs/endtoend_val_t2_$tag.json; rm -rf runs/eval_${tag}_val; mv songs_eval runs/eval_${tag}_val; echo "$tag done $(date +%H:%M:%S)"; }
e2e() { tag=$1; shift; $PY src/endtoend.py 62 val keep=true "$@" > runs/e2e_val_$tag.log 2>&1 && kept $tag || { echo "$tag FAILED: $(tail -3 runs/e2e_val_$tag.log | cut -c1-300)"; cp $keep runs/endtoend_val.json; }; }
for k in 0 1 2; do e2e now107s$k seed=$k; done
cp $keep runs/endtoend_val.json
for k in 0 1 2; do same=0; n=0; for f in runs/eval_r5f10d102s${k}_val/*/*.sm; do n=$((n+1)); cmp -s "$f" "runs/eval_now107s${k}_val/${f#runs/eval_r5f10d102s${k}_val/}" && same=$((same+1)); done; echo "seed $k: $same of $n .sm files the same as r5f10d102 (11-19, before the deletions)"; done
echo "=== scores"
ARMS="r5f10d102 now107 now106"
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
K = sorted(k for k in first[0]["critic"]["gen"] if k in first[0]["critic"]["human"])
for nm, sl in (("up to Medium", (0, 1, 2)), ("Hard up", (3, 4))):
    for k in K:
        v = {m: [np.nanmean([r["critic"]["gen"].get(k, np.nan) for r in R[t] if r["slot"] in sl]) for t in ts] for m, ts in G.items()}
        h = np.nanmean([r["critic"]["human"].get(k, np.nan) for r in first if r["slot"] in sl]); b = v[base]; lo, hi = min(b), max(b)
        flag = lambda xs: "AWAY" if abs(np.mean(xs) - h) > abs(np.mean(b) - h) + (hi - lo) else ""
        print(f"  {nm:12s} {k[:58]:58s} " + " | ".join(" ".join(f"{x:.3f}" for x in xs) + (" " + flag(xs) if m != base else "") for m, xs in v.items()) + f" | {h:.3f}")
P
echo "finished $(date +%H:%M)"
