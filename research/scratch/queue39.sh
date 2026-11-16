#!/bin/bash
# After queue38: the half-bar rhythm model retrained with three inputs about repeating (b8), against b5:
# alone on validation charts, on human history, and in the whole pipeline on the three seeds the baseline has.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue38.sh" > /dev/null; do /bin/sleep 20; done
t0=$(date +%s); .venv/bin/python -W ignore $S/b6.py tune b8 4000 copy_in=true > runs/b8_train.log 2>&1; echo "b8 trained $(date +%H:%M), $(( $(date +%s) - t0 )) s"
grep validation runs/b8_train.log | cut -c1-120 | tail -8
[ -f runs/b8/best.pt ] || { echo "no model written:"; tail -3 runs/b8_train.log | cut -c1-200; exit 1; }
.venv/bin/python -W ignore $S/chain_twins.py mps 110 b5 b8 2>&1 | grep -v "level .* of each song" | cut -c1-520
.venv/bin/python -W ignore $S/copy_rate.py b8 2>&1 | tail -9 | cut -c1-300
cp runs/endtoend_test.json $S/endtoend_test_keep4.json
for k in 0 1 2; do .venv/bin/python src/endtoend.py 62 test bars=b8 seed=$k > runs/e2e_t2_b8s$k.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_b8s$k.json; echo "b8 seed $k done $(date +%H:%M)"; done
cp $S/endtoend_test_keep4.json runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_seed t2_seed1 t2_seed2 t2_b8s0 t2_b8s1 t2_b8s2 2>&1 | grep -v -i warn
.venv/bin/python -W ignore - <<'P'
import json, numpy as np
K = ["bars that repeat an earlier bar's rhythm", "bar sounds like an earlier bar: bars per chart", "bars with exactly as many steps as the bar before, %", "different bar rhythms per 100 bars", "bars filled by the chart's 4 favourite bar rhythms, %", "on 16th notes, %", "on triplet or swung positions, %", "longest run of steps under 0.17 s apart, steps", "steps per 10 s follow the song's intensity (-1..1)", "steps per bar: how alike a bar is to the next bar (-1..1)"]
G = {"b5": ("t2_seed", "t2_seed1", "t2_seed2"), "b8": ("t2_b8s0", "t2_b8s1", "t2_b8s2")}
R = {t: json.load(open(f"runs/endtoend_test_{t}.json"))["charts"] for ts in G.values() for t in ts}
print("three seeds each: b5 runs | b8 runs | human")
print("  overlap:", " | ".join(" ".join(f"{np.mean([r['f20'] for r in R[t]]):.3f}" for t in ts) for ts in G.values()))
print("  steps per human step (B-E, Medium, H-C):", " | ".join(" ".join("/".join(f"{np.median([r['n_gen'] / max(r['n_human'], 1) for r in R[t] if r['slot'] in sl]):.2f}" for sl in ((0, 1), (2,), (3, 4))) for t in ts) for ts in G.values()))
for nm, sl in (("Beginner-Medium", (0, 1, 2)), ("Hard-Challenge", (3, 4))):
    print(" ", nm)
    for k in K:
        v = {m: [np.nanmean([r["critic"]["gen"].get(k, np.nan) for r in R[t] if r["slot"] in sl]) for t in ts] for m, ts in G.items()}; h = np.nanmean([r["critic"]["human"].get(k, np.nan) for r in R["t2_seed"] if r["slot"] in sl])
        print(f"     {k[:50]:50s} " + " | ".join(" ".join(f"{x:6.2f}" for x in v[m]) + f" (mean {np.mean(v[m]):.2f})" for m in G) + f" | {h:.2f}")
P
echo "finished $(date +%H:%M)"
