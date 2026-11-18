#!/bin/bash
# 2026-11-17 (NOTEBOOK "Plan: f5 in the generator without the note-value mask"): g5 = g4 with NOMASK=1, 62 validation songs,
# seeds 0-2, beside dwn0-2 and g4a-c. Waits for every job of the project.
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"; export SPLIT=val; clean() { grep -v -i "warn\|pkg_res"; }
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue(7[0-9]|8[0-8])\.sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
keep=runs/endtoend_val_keep89.json; cp runs/endtoend_val.json $keep
G="env FILL=f5 CODE=level WAY=write GUIDE=1 NOMASK=1 $PY $R/e2e_fill.py"
$G src/endtoend.py 2 val bars=b11s dynamics=1.0 seed=0 > runs/e2e_val_try89.log 2>&1 || { echo "trial FAILED: $(tail -2 runs/e2e_val_try89.log | cut -c1-300)"; cp $keep runs/endtoend_val.json; exit 1; }
echo "trial passed $(date +%H:%M:%S)"
kept() { tag=$1; mv runs/endtoend_val.json runs/endtoend_val_t2_$tag.json; rm -rf runs/eval_${tag}_val; mv songs_eval runs/eval_${tag}_val; echo "$tag done $(date +%H:%M:%S)"; }
i=0; for t in g5a g5b g5c; do $G src/endtoend.py 62 val keep=true bars=b11s dynamics=1.0 seed=$i > runs/e2e_val_$t.log 2>&1 && kept $t || { echo "$t FAILED: $(tail -1 runs/e2e_val_$t.log | cut -c1-200)"; cp $keep runs/endtoend_val.json; exit 1; }; i=$((i + 1)); done
cp $keep runs/endtoend_val.json
ALL="dwn0 dwn1 dwn2 g4a g4b g4c g5a g5b g5c"
$PY $R/judge_fair.py val $(for t in $ALL; do echo -n "t2_$t "; done) 2>&1 | clean
$PY $R/rest_list.py $ALL 2>&1 | clean | grep "charts;"
$PY $R/counts.py dwn=dwn0,dwn1,dwn2 g4=g4a,g4b,g4c g5=g5a,g5b,g5c 2>&1 | grep -v pkg_resources | cut -c1-420
for t in g5a g5b g5c; do echo "$t, whole-chart critic: $($PY $R/pipe_critic.py keyed c_pipe2 val:runs/eval_${t}_val 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
$PY - dwn0 dwn1 dwn2 g4a g4b g4c g5a g5b g5c <<'PYEOF'
import json, sys, numpy as np
for t in sys.argv[1:]:
    r = json.load(open(f"runs/endtoend_val_t2_{t}.json"))["charts"]; grp = ((0,), (1,), (2,), (3,), (4,))
    off = lambda who, s, k: 100 * np.mean([x[who][k] for x in r if x["slot"] == s])
    print(f"{t:5s} overlap {np.mean([x['f20'] for x in r]):.3f} | steps per human step Beginner / Easy / Medium / Hard / Challenge: " + " / ".join(f"{np.median([x['n_gen'] / x['n_human'] for x in r if x['slot'] in s]):.2f}" for s in grp)
          + f" | Beginner off quarters: human {100 - off('human', 0, 'quarter'):.1f}% ours {100 - off('gen', 0, 'quarter'):.1f}% | Easy on 16ths or other: human {off('human', 1, 'sixteenth') + off('human', 1, 'other'):.1f}% ours {off('gen', 1, 'sixteenth') + off('gen', 1, 'other'):.1f}%")
PYEOF
echo "--- Skye's four yardsticks, g5 (g5a-c pooled)"; $PY $R/play_measures.py g5a g5b g5c 2>&1 | clean | cut -c1-330
echo "finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
