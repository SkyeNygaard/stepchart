#!/bin/bash
# After queue25: the whole pipeline on the 54 test songs with the rhythm model that was shown its own easier chart in
# training (b7) in place of b5; freeze-length model h1 as in the t2_h1 run, so the two differ in the rhythm model only.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue2[45].sh" > /dev/null; do /bin/sleep 20; done
echo "GPU free $(date +%H:%M)"
cp runs/endtoend_test.json $S/endtoend_test_hfit2.json
.venv/bin/python src/endtoend.py 62 test keep=true hold_model=h1 bars=b7 > runs/e2e_t2_h1b7.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_h1b7.json
mkdir -p runs/eval_h1b7; for d in songs_eval/*/; do n=$(basename "$d"); mkdir -p "runs/eval_h1b7/$n" && cp "$d"/*.sm "$d"/info.json "runs/eval_h1b7/$n/" 2>/dev/null; done
cp $S/endtoend_test_hfit2.json runs/endtoend_test.json; echo "run done $(date +%H:%M)"
.venv/bin/python -W ignore $S/judge_fair.py test t2_h1 t2_h1b7 2>&1 | grep -v -i warn
.venv/bin/python $S/fit_cmp.py t2_h1 t2_h1b7 2>&1 | grep -E "^t2|follow the song|longest run of steps|most steps in any 8" | cut -c1-330
.venv/bin/python -W ignore - <<'P'
import json, numpy as np
K = ["bars filled by the chart's 4 favourite bar rhythms, %", "different bar rhythms per 100 bars", "on 16th notes, %", "on triplet or swung positions, %", "bars that repeat an earlier bar's rhythm"]
for tag in ("t2_h1", "t2_h1b7"):
    R = json.load(open(f"runs/endtoend_test_{tag}.json"))["charts"]
    for nm, sl in (("Beginner-Medium", (0, 1, 2)), ("Hard-Challenge", (3, 4))):
        print(tag, nm, " | ".join(f"{k[:34]}: human {np.mean([r['critic']['human'][k] for r in R if r['slot'] in sl]):.1f}, ours {np.mean([r['critic']['gen'][k] for r in R if r['slot'] in sl]):.1f}" for k in K))
P
echo "finished $(date +%H:%M)"
