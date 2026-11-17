#!/bin/bash
# 2026-11-17 (NOTEBOOK "Plan: the generator again with the place-ranked settling"): g2 = the pipeline with its rhythm stage
# replaced (e2e_fill.py), seeds 0-2, against the cleaned pipeline's dwn0-2. Waits for every job of the project.
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue7[0-9].sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
keep=runs/endtoend_test_keep79.json; cp runs/endtoend_test.json $keep; TAGS=()
run() { tag=$1; shift; WAY=efade_0_32 $PY $R/e2e_fill.py src/endtoend.py 62 test keep=true bars=b11s dynamics=1.0 "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-200)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; TAGS+=($tag); echo "$tag done $(date +%H:%M)"; }
run g2a seed=0 || { cp $keep runs/endtoend_test.json; exit 1; }
run g2b seed=1; run g2c seed=2
cp $keep runs/endtoend_test.json
ALL="dwn0 dwn1 dwn2 g2a g2b g2c"
$PY $R/judge_fair.py test $(for t in $ALL; do echo -n "t2_$t "; done) 2>&1 | grep -v -i "warn\|pkg_res"
$PY $R/rest_measures.py $(for t in $ALL; do echo -n "$t=$t "; done) 2>&1 | grep -v Warn
$PY $R/rest_list.py $ALL 2>&1 | grep -v -i "warn\|pkg_res" | grep "charts;"
$PY $R/counts.py $(for t in $ALL; do echo -n "$t=$t "; done) 2>&1 | grep -v pkg_resources | cut -c1-420
for t in g2a g2b g2c; do echo "$t, whole-chart critic: $($PY $R/pipe_critic.py keyed c_pipe2 test:runs/eval_${t}_test 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
$PY - $ALL <<'PYEOF'
import json, sys, numpy as np
for t in sys.argv[1:]:
    r = json.load(open(f"runs/endtoend_test_t2_{t}.json"))["charts"]; grp = ((0, 1), (2,), (3, 4))
    g = lambda sel, who, k: 100 * np.mean([x[who][k] for x in r if sel(x["slot"])]); lo, hi = (lambda s: s < 3), (lambda s: s >= 3)
    print(f"{t:5s} overlap {np.mean([x['f20'] for x in r]):.3f} (of our steps on a human step {np.mean([x['p'] for x in r]):.3f}, of the human's written {np.mean([x['r'] for x in r]):.3f}) | steps per human step B-E / Medium / H-C: "
          + " / ".join(f"{np.median([x['n_gen'] / x['n_human'] for x in r if x['slot'] in s]):.2f}" for s in grp)
          + f" | jumps, up to Medium {g(lo, 'human', 'jumps'):.2f} -> {g(lo, 'gen', 'jumps'):.2f}, Hard up {g(hi, 'human', 'jumps'):.2f} -> {g(hi, 'gen', 'jumps'):.2f}"
          + f" | freezes {g(lo, 'human', 'holds'):.2f} -> {g(lo, 'gen', 'holds'):.2f}, {g(hi, 'human', 'holds'):.2f} -> {g(hi, 'gen', 'holds'):.2f} | charts {len(r)}")
PYEOF
echo "--- Skye's four yardsticks, the cleaned pipeline (dwn0-2 pooled)"; $PY $R/play_measures.py dwn0 dwn1 dwn2 2>&1 | grep -v -i "warn\|pkg_res" | cut -c1-330
echo "--- the same, the fill-in generator (g2a-c pooled)"; $PY $R/play_measures.py g2a g2b g2c 2>&1 | grep -v -i "warn\|pkg_res" | cut -c1-330
echo "finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
