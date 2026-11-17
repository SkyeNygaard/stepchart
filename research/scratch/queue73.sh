#!/bin/bash
# 2026-11-17 (NOTEBOOK "Plan: which arrow dial stays"): after cleanup 4. (1) the pilot's missing split: of its steps how
# many sit on a human step, of the human's how many it writes (free_run.py). (2) whole-pipeline identity on the GPU: the
# cleaned code with the two remaining arrow dials off must write the charts of queue70's "six rules off", seed 0.
# (3) the two candidates, seeds 0-2: everything off but the jump nudge / but the first-beat jump. Waits for queue72.
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"
while pgrep -f "queue72.sh" > /dev/null; do sleep 10; done
echo "starts $(date +%H:%M)"
$PY $R/free_run.py mps s_base:base f1s:fine > runs/free_run_split.log 2>&1; grep -v -i "warn\|pkg_res" runs/free_run_split.log | cut -c1-520
F=$($PY -c "import json; print(json.dumps(json.load(open('runs/feel.json'))['w']).replace(' ', ''))"); M="bars_dial=feel feel_from=2 feel=$F dynamics=1.0"
keep=runs/endtoend_test_keep73.json; cp runs/endtoend_test.json $keep; TAGS=()
run() { tag=$1; shift; $PY src/endtoend.py 62 test keep=true bars=b11s $M "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-160)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; TAGS+=($tag); echo "$tag done $(date +%H:%M)"; }
run idn0 seed=0 jump_bias=0 down_jump=0 || { cp $keep runs/endtoend_test.json; exit 1; }
same=$(diff -rq -x info.json -x "*.ogg" runs/eval_idn0_test runs/eval_six0_test | wc -l | tr -d ' '); echo "identity on the GPU: $(find runs/eval_idn0_test -name '*.sm' | wc -l | tr -d ' ') chart files, $same differ from queue70's six0"
for n in 0 1 2; do run nud$n seed=$n down_jump=0; done
for n in 0 1 2; do run dwn$n seed=$n jump_bias=0; done
cp $keep runs/endtoend_test.json
ALL="cln0 cln1 cln2 six0 six1 six2 nud0 nud1 nud2 dwn0 dwn1 dwn2"
$PY $R/judge_fair.py test $(for t in $ALL; do echo -n "t2_$t "; done) 2>&1 | grep -v -i "warn\|pkg_res"
$PY $R/rest_list.py $ALL 2>&1 | grep -v -i "warn\|pkg_res" | grep "charts;"
for t in nud0 nud1 nud2 dwn0 dwn1 dwn2; do echo "$t, whole-chart critic: $($PY $R/pipe_critic.py keyed c_pipe2 test:runs/eval_${t}_test 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
$PY - $ALL <<'PYEOF'
import json, sys, numpy as np
for t in sys.argv[1:]:                                           # overlap, steps per human step, jumps and freezes per 100 steps (human -> ours)
    r = json.load(open(f"runs/endtoend_test_t2_{t}.json"))["charts"]
    g = lambda sel, who, k: 100 * np.mean([x[who][k] for x in r if sel(x["slot"])]); lo, hi = (lambda s: s < 3), (lambda s: s >= 3)
    print(f"{t:6s} overlap {np.mean([x['f20'] for x in r]):.3f} | steps per human step, up to Medium {np.median([x['n_gen'] / x['n_human'] for x in r if x['slot'] < 3]):.2f}, Hard up {np.median([x['n_gen'] / x['n_human'] for x in r if x['slot'] >= 3]):.2f}"
          f" | jumps, up to Medium {g(lo, 'human', 'jumps'):.2f} -> {g(lo, 'gen', 'jumps'):.2f}, Hard up {g(hi, 'human', 'jumps'):.2f} -> {g(hi, 'gen', 'jumps'):.2f}"
          f" | freezes, up to Medium {g(lo, 'human', 'holds'):.2f} -> {g(lo, 'gen', 'holds'):.2f}, Hard up {g(hi, 'human', 'holds'):.2f} -> {g(hi, 'gen', 'holds'):.2f}")
PYEOF
echo "finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
