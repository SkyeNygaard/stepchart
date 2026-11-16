#!/bin/bash
# After queue39: the 54 test songs written the way a NEW song is - with the "only where something audibly starts" rule
# on (the benchmark has always had it off). Do steps on silent beats, and what the whole-chart critic hears, go away?
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue3[89].sh" > /dev/null; do /bin/sleep 20; done
cp runs/endtoend_test.json $S/endtoend_test_keep5.json
.venv/bin/python src/endtoend.py 62 test keep=true honest=true > runs/e2e_t2_honest.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_honest.json; rm -rf runs/eval_honest_test; mv songs_eval runs/eval_honest_test; echo "rule-on run done $(date +%H:%M)"
cp $S/endtoend_test_keep5.json runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_seed t2_seed1 t2_seed2 t2_honest 2>&1 | grep -v -i warn
.venv/bin/python -W ignore $S/onsets.py test:runs/eval_honest_test 2>&1 | grep -E "charts \(|Beginner|Medium|Hard|STRONG|steps that sit|quarter-note positions without|eighth positions without" | cut -c1-150
for c in c_pipe2 c_pipe3; do [ -f runs/$c/best.pt ] && echo "$c on rule-on charts: $(.venv/bin/python -W ignore $S/pipe_critic.py keyed $c test:runs/eval_honest_test 2>&1 | grep -E 'ranks the human|audio silenced|where sounds start hidden' | cut -c1-200 | tr '\n' '|')"; done
.venv/bin/python -W ignore - <<'P'
import json, numpy as np
for tag in ("t2_seed", "t2_honest"):
    R = json.load(open(f"runs/endtoend_test_{tag}.json"))["charts"]
    print(tag, "overlap", round(float(np.mean([r['f20'] for r in R])), 3), "by group", [round(float(np.mean([r['f20'] for r in R if r['slot'] in sl])), 3) for sl in ((0, 1), (2,), (3, 4))], "| steps per human step:", [round(float(np.median([r['n_gen'] / max(r['n_human'], 1) for r in R if r['slot'] in sl])), 3) for sl in ((0, 1), (2,), (3, 4))])
P
echo "finished $(date +%H:%M)"
