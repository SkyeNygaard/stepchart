#!/bin/bash
# 2026-11-17 (NOTEBOOK "Plan: today's rhythm stage against the timing network alone"): the timing-only path (no rhythm
# network; bars= ) on the 62 validation songs, seeds 0-2, beside dwn0-2 of queue84; every measure. Waits for every job.
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"; export SPLIT=val; clean() { grep -v -i "warn\|pkg_res"; }
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue(7[0-9]|8[0-5])\.sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
keep=runs/endtoend_val_keep86.json; cp runs/endtoend_val.json $keep
$PY src/endtoend.py 2 val bars= seed=0 > runs/e2e_val_tim_try.log 2>&1 || { echo "trial FAILED: $(tail -2 runs/e2e_val_tim_try.log | cut -c1-300)"; cp $keep runs/endtoend_val.json; exit 1; }
grep "val songs" runs/e2e_val_tim_try.log | cut -c1-160; echo "trial passed $(date +%H:%M:%S)"
kept() { tag=$1; mv runs/endtoend_val.json runs/endtoend_val_t2_$tag.json; rm -rf runs/eval_${tag}_val; mv songs_eval runs/eval_${tag}_val; echo "$tag done $(date +%H:%M:%S)"; }
for n in 0 1 2; do $PY src/endtoend.py 62 val keep=true bars= seed=$n > runs/e2e_val_tim$n.log 2>&1 && kept tim$n || { echo "tim$n FAILED: $(tail -1 runs/e2e_val_tim$n.log | cut -c1-200)"; cp $keep runs/endtoend_val.json; exit 1; }; done
cp $keep runs/endtoend_val.json
ALL="dwn0 dwn1 dwn2 tim0 tim1 tim2"
$PY $R/judge_fair.py val $(for t in $ALL; do echo -n "t2_$t "; done) 2>&1 | clean
$PY $R/rest_measures.py $(for t in $ALL; do echo -n "$t=$t "; done) 2>&1 | grep -v Warn
$PY $R/rest_list.py $ALL 2>&1 | clean | grep "charts;"
$PY $R/counts.py dwn=dwn0,dwn1,dwn2 tim=tim0,tim1,tim2 2>&1 | grep -v pkg_resources | cut -c1-420
for t in tim0 tim1 tim2; do echo "$t, whole-chart critic: $($PY $R/pipe_critic.py keyed c_pipe2 val:runs/eval_${t}_val 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
$PY - $ALL <<'PYEOF'
import json, sys, numpy as np
for t in sys.argv[1:]:
    r = json.load(open(f"runs/endtoend_val_t2_{t}.json"))["charts"]; grp = ((0, 1), (2,), (3,), (4,))
    g = lambda sel, who, k: 100 * np.mean([x[who][k] for x in r if sel(x["slot"])]); lo, hi = (lambda s: s < 3), (lambda s: s >= 3)
    print(f"{t:5s} overlap {np.mean([x['f20'] for x in r]):.3f} (of our steps on a human step {np.mean([x['p'] for x in r]):.3f}, of the human's written {np.mean([x['r'] for x in r]):.3f}) | steps per human step B-E / Medium / Hard / Challenge: "
          + " / ".join(f"{np.median([x['n_gen'] / x['n_human'] for x in r if x['slot'] in s]):.2f}" for s in grp)
          + " | 16ths, human -> ours: " + ", ".join(f"{nm} {100 * np.mean([x['human']['sixteenth'] for x in r if x['slot'] == s]):.1f} -> {100 * np.mean([x['gen']['sixteenth'] for x in r if x['slot'] == s]):.1f}" for nm, s in (("Medium", 2), ("Hard", 3), ("Challenge", 4)))
          + f" | jumps, up to Medium {g(lo, 'human', 'jumps'):.2f} -> {g(lo, 'gen', 'jumps'):.2f}, Hard up {g(hi, 'human', 'jumps'):.2f} -> {g(hi, 'gen', 'jumps'):.2f} | freezes {g(lo, 'human', 'holds'):.2f} -> {g(lo, 'gen', 'holds'):.2f}, {g(hi, 'human', 'holds'):.2f} -> {g(hi, 'gen', 'holds'):.2f}"
          + f" | first step: human {np.median([x['first_human'] for x in r]):.1f} s, ours {np.median([x['first_gen'] for x in r]):.1f} s | charts {len(r)}")
PYEOF
echo "--- Skye's four yardsticks, timing alone (tim0-2 pooled; the rhythm stage's are in queue84's rerun)"; $PY $R/play_measures.py tim0 tim1 tim2 2>&1 | clean | cut -c1-330
echo "finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
