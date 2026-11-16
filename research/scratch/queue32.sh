#!/bin/bash
# After the whole-chart critic: does judging "this bar sounds like that earlier bar" BEFORE the intensity push bring
# back rhythm repeats? (meta twins_calm; whole pipeline, 54 test songs, against t2_fast)
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue31.sh" > /dev/null; do /bin/sleep 20; done
cp runs/endtoend_test.json $S/endtoend_test_fastkept.json
t0=$(date +%s); .venv/bin/python src/endtoend.py 62 test twins_calm=true > runs/e2e_t2_twins.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_twins.json; echo "twins run done $(date +%H:%M), $(( $(date +%s) - t0 )) s"
cp $S/endtoend_test_fastkept.json runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_fast t2_twins 2>&1 | grep -v -i warn
.venv/bin/python -W ignore - <<'P'
import json, numpy as np
K = ["bars that repeat an earlier bar's rhythm", "bar sounds like an earlier bar: bars per chart", "bar sounds like an earlier bar: identical arrows, %", "bars with exactly as many steps as the bar before, %", "different bar rhythms per 100 bars", "bars filled by the chart's 4 favourite bar rhythms, %",
     "steps per bar: how alike a bar is to the next bar (-1..1)", "on 16th notes, %", "longest run of steps under 0.17 s apart, steps", "steps per 10 s follow the song's intensity (-1..1)"]
for tag in ("t2_fast", "t2_twins"):
    R = json.load(open(f"runs/endtoend_test_{tag}.json"))["charts"]
    print(tag, "steps written per human step (typical): " + ", ".join(f"{nm} {np.median([r['n_gen'] / max(r['n_human'], 1) for r in R if r['slot'] in sl]):.3f}" for nm, sl in (("Beginner-Easy", (0, 1)), ("Medium", (2,)), ("Hard-Challenge", (3, 4)))))
    for nm, sl in (("Beginner-Medium", (0, 1, 2)), ("Hard-Challenge", (3, 4))):
        print("   ", nm, " | ".join(f"{k[:40]}: human {np.nanmean([r['critic']['human'].get(k, np.nan) for r in R if r['slot'] in sl]):.2f}, ours {np.nanmean([r['critic']['gen'].get(k, np.nan) for r in R if r['slot'] in sl]):.2f}" for k in K))
P
echo "finished $(date +%H:%M)"
