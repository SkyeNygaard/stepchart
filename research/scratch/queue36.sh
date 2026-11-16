#!/bin/bash
# After queue35: how much do two generations of the SAME settings differ? The 54 test songs with two other seeds.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue35.sh" > /dev/null; do /bin/sleep 20; done
cp runs/endtoend_test.json $S/endtoend_test_keep.json
for k in 1 2; do .venv/bin/python src/endtoend.py 62 test seed=$k keep=true > runs/e2e_t2_seed$k.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_seed$k.json; rm -rf runs/eval_seed${k}_test; mv songs_eval runs/eval_seed${k}_test; echo "seed $k done $(date +%H:%M)"; done
cp $S/endtoend_test_keep.json runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_seed t2_seed1 t2_seed2 2>&1 | grep -v -i warn
for k in "" 1 2; do echo "seed ${k:-0}: $(.venv/bin/python -W ignore $S/pipe_critic.py keyed c_pipe2 test:runs/eval_seed${k}_test 2>&1 | grep 'ranks the human' | cut -c1-200)"; done
.venv/bin/python -W ignore - <<'P'
import json, numpy as np
K = ["bars that repeat an earlier bar's rhythm", "bars with exactly as many steps as the bar before, %", "different bar rhythms per 100 bars", "bars filled by the chart's 4 favourite bar rhythms, %", "on 16th notes, %", "longest run of steps under 0.17 s apart, steps", "steps per 10 s follow the song's intensity (-1..1)", "fast same-panel repeats per 100", "left foot's share of steps, %"]
for tag in ("t2_seed", "t2_seed1", "t2_seed2"):
    R = json.load(open(f"runs/endtoend_test_{tag}.json"))["charts"]
    print(tag, "overlap by difficulty group:", " ".join(f"{np.mean([r['f20'] for r in R if r['slot'] in sl]):.3f}" for sl in ((0, 1), (2,), (3, 4))), "| Hard-Challenge:", " | ".join(f"{k[:28]} {np.nanmean([r['critic']['gen'].get(k, np.nan) for r in R if r['slot'] in (3, 4)]):.2f}" for k in K))
P
echo "finished $(date +%H:%M)"
