#!/bin/bash
# The combined check: freeze-length model h1, per-song jump / freeze character, same-panel-repeat dial off (jack_bias 0),
# bar-start-jump dial 0.3 (was 0.4). Whole pipeline, 54 test songs, charts kept.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
cp runs/endtoend_test.json $S/endtoend_test_hfit2.json
.venv/bin/python src/endtoend.py 62 test keep=true hold_model=h1 "arrow_style_q=$(cat runs/style_q.json)" jack_bias=0 down_jump=0.3 > runs/e2e_t2_h1sj.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_h1sj.json
mkdir -p runs/eval_h1sj; for d in songs_eval/*/; do n=$(basename "$d"); mkdir -p "runs/eval_h1sj/$n" && cp "$d"/*.sm "$d"/info.json "runs/eval_h1sj/$n/" 2>/dev/null; done
cp $S/endtoend_test_hfit2.json runs/endtoend_test.json; echo "run done $(date +%H:%M)"
.venv/bin/python -W ignore $S/judge_fair.py test t2_hfit2 t2_h1 t2_h1s t2_h1sj 2>&1 | grep -v -i warn
.venv/bin/python -W ignore - <<'P'
import json, numpy as np
K = ["fast same-panel repeats per 100", "bars that open with a jump, %", "jumps on the first beat of a bar, % of jumps", "last step is a jump or a hold, %", "back-and-forth between two panels (A-B-A), % of steps", "four different panels in four steps, %", "repeated-rhythm bars with identical arrows, %", "crossed-leg steps per 100", "fast double steps per 100 steps"]
for tag in ("t2_h1s", "t2_h1sj"):
    R = json.load(open(f"runs/endtoend_test_{tag}.json"))["charts"]
    for nm, sl in (("Beginner-Medium", (0, 1, 2)), ("Hard-Challenge", (3, 4))):
        print(tag, nm, " | ".join(f"{k[:30]}: human {np.nanmean([r['critic']['human'][k] for r in R if r['slot'] in sl]):.2f}, ours {np.nanmean([r['critic']['gen'][k] for r in R if r['slot'] in sl]):.2f}" for k in K))
P
.venv/bin/python $S/shares.py t2_h1sj | cut -c1-330
.venv/bin/python -W ignore $S/craft_checks.py same 2>&1 | grep -v -i "warn\|pkg_res\|__import__\|^levels" | cut -c1-110
for c in c_gen2 c_dmg; do echo "$c on eval_h1sj: $(.venv/bin/python -W ignore src/critic.py pipeline $c runs/eval_h1sj 2>&1 | tr -d '\n' | cut -c1-330)"; done
echo "finished $(date +%H:%M)"
