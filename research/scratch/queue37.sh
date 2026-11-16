#!/bin/bash
# After queue36: the half-bar rhythm model retrained with three inputs about repeating (b8), against b5.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue3[56].sh" > /dev/null; do /bin/sleep 20; done
t0=$(date +%s); .venv/bin/python -W ignore $S/b6.py tune b8 4000 copy_in=true > runs/b8_train.log 2>&1; echo "b8 trained $(date +%H:%M), $(( $(date +%s) - t0 )) s"; echo "b5's training, for comparison:"; grep validation runs/b5_train.log | cut -c1-120 | tail -12
grep validation runs/b8_train.log | cut -c1-120 | tail -8
.venv/bin/python -W ignore $S/chain_twins.py mps 110 b5 b8 2>&1 | grep -v "level .* of each song" | cut -c1-520
.venv/bin/python -W ignore $S/copy_rate.py b8 2>&1 | tail -9 | cut -c1-300
cp runs/endtoend_test.json $S/endtoend_test_keep2.json
.venv/bin/python src/endtoend.py 62 test bars=b8 > runs/e2e_t2_b8.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_b8.json; echo "b8 pipeline run done $(date +%H:%M)"
cp $S/endtoend_test_keep2.json runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_seed t2_b8 2>&1 | grep -v -i warn
.venv/bin/python -W ignore - <<'P'
import json, numpy as np
K = ["bars that repeat an earlier bar's rhythm", "bar sounds like an earlier bar: bars per chart", "bars with exactly as many steps as the bar before, %", "different bar rhythms per 100 bars", "bars filled by the chart's 4 favourite bar rhythms, %", "on 16th notes, %", "on triplet or swung positions, %", "longest run of steps under 0.17 s apart, steps", "steps per 10 s follow the song's intensity (-1..1)"]
for tag in ("t2_seed", "t2_b8"):
    R = json.load(open(f"runs/endtoend_test_{tag}.json"))["charts"]
    print(tag, "overlap", round(float(np.mean([r['f20'] for r in R])), 3), "| steps written per human step (typical): " + ", ".join(f"{nm} {np.median([r['n_gen'] / max(r['n_human'], 1) for r in R if r['slot'] in sl]):.3f}" for nm, sl in (("Beginner-Easy", (0, 1)), ("Medium", (2,)), ("Hard-Challenge", (3, 4)))))
    for nm, sl in (("Beginner-Medium", (0, 1, 2)), ("Hard-Challenge", (3, 4))):
        print("   ", nm, " | ".join(f"{k[:40]}: human {np.nanmean([r['critic']['human'].get(k, np.nan) for r in R if r['slot'] in sl]):.2f}, ours {np.nanmean([r['critic']['gen'].get(k, np.nan) for r in R if r['slot'] in sl]):.2f}" for k in K))
P
echo "finished $(date +%H:%M)"
