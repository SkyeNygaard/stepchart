# 11-17 10:35 pm: a shorter look-back for the arrows (NOTEBOOK "Plan: a shorter look-back for the arrows", written
# before it runs). Shipped settings (f6, no timing network), 62 validation songs, seeds 0-2: now (192), 128, 96.
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"; export SPLIT=val; clean() { grep -v -i "warn\|pkg_res"; }
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue(8[0-9]|9[0-6])\.sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
keep=runs/endtoend_val_keep97.json; cp runs/endtoend_val.json $keep
$PY src/endtoend.py 2 val arrows_look=96 > runs/e2e_val_try97.log 2>&1 || { echo "trial FAILED: $(tail -2 runs/e2e_val_try97.log | cut -c1-300)"; cp $keep runs/endtoend_val.json; exit 1; }
echo "trial passed $(date +%H:%M:%S)"
kept() { tag=$1; mv runs/endtoend_val.json runs/endtoend_val_t2_$tag.json; rm -rf runs/eval_${tag}_val; mv songs_eval runs/eval_${tag}_val; echo "$tag done $(date +%H:%M:%S)"; }
for k in 0 1 2; do
  for v in "lk192:" "lk128:arrows_look=128" "lk96:arrows_look=96"; do
    t=${v%%:*}s$k; s=${v#*:}
    $PY src/endtoend.py 62 val keep=true seed=$k $s > runs/e2e_val_$t.log 2>&1 && kept $t || { echo "$t FAILED: $(tail -1 runs/e2e_val_$t.log | cut -c1-200)"; cp $keep runs/endtoend_val.json; exit 1; }
  done
done
cp $keep runs/endtoend_val.json
echo "--- judge (arrow measures only is the rule)"; $PY $R/judge_fair.py val $(for a in 192 128 96; do for k in 0 1 2; do echo -n "t2_lk${a}s$k "; done; done) 2>&1 | clean | tail -10
for a in 192 128 96; do for k in 0 1 2; do echo "lk${a}s$k, whole-chart critic: $($PY $R/pipe_critic.py keyed c_pipe2 val:runs/eval_lk${a}s${k}_val 2>&1 | grep 'ranks the human' | cut -c60-200)"; done; done
$PY - <<'P'
import json, numpy as np
G = {f"look {a}": tuple(f"lk{a}s{k}" for k in range(3)) for a in (192, 128, 96)}; R = {t: json.load(open(f"runs/endtoend_val_t2_{t}.json"))["charts"] for ts in G.values() for t in ts}
first = R["lk192s0"]
arrowish = lambda k: any(w in k for w in ("arrows", "double", "crossed", "twisted", "same-panel", "jump", "foot", "holds", "back-and-forth", "four different", "jumps and freezes", "freeze", "panel", "Left", "Down", "Up", "Right"))
K = sorted(k for k in first[0]["critic"]["gen"] if arrowish(k) and k in first[0]["critic"]["human"])
print("arrow-side counts;", " | ".join(G), "| human"); print("  overlap (the steps are the same, so this must not move): " + " | ".join(" ".join(f"{np.mean([r['f20'] for r in R[t]]):.3f}" for t in ts) for ts in G.values()))
for nm, sl in (("up to Medium", (0, 1, 2)), ("Hard up", (3, 4))):
    for k in K:
        v = {m: [np.nanmean([r["critic"]["gen"].get(k, np.nan) for r in R[t] if r["slot"] in sl]) for t in ts] for m, ts in G.items()}
        h = np.nanmean([r["critic"]["human"].get(k, np.nan) for r in first if r["slot"] in sl]); b = v["look 192"]; lo, hi = min(b), max(b)
        flag = lambda xs: "AWAY" if abs(np.mean(xs) - h) > abs(np.mean(b) - h) + (hi - lo) else ""
        print(f"  {nm:12s} {k[:58]:58s} " + " | ".join(" ".join(f"{x:.3f}" for x in xs) + (" " + flag(xs) if m != "look 192" else "") for m, xs in v.items()) + f" | {h:.3f}")
P
echo "finished $(date +%H:%M)"
