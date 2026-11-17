#!/bin/bash
# After queue39/40: three one-change trials on the 54 test songs, seed 0, against t2_seed (same draws, so chart for chart):
# the density dial keeping the level's own draft when its count is within 10% / 20%; the intensity push at 1.0 from Hard up.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue39.sh|scratchpad/queue40.sh" > /dev/null; do /bin/sleep 20; done
cp runs/endtoend_test.json $S/endtoend_test_keep6.json
for v in "band10 bars_band=0.1" "band20 bars_band=0.2" "dynhard dynamics_hard=1.0"; do set -- $v
  .venv/bin/python src/endtoend.py 62 test keep=true "$2" > runs/e2e_t2_$1.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$1.json; rm -rf runs/eval_$1_test; mv songs_eval runs/eval_$1_test; echo "$1 done $(date +%H:%M)"
done
cp $S/endtoend_test_keep6.json runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_seed t2_band10 t2_band20 t2_dynhard 2>&1 | grep -v -i warn
.venv/bin/python -W ignore - <<'P'
import json, numpy as np
K = ["on 16th notes, %", "longest run of 16ths or faster, steps", "longest run of steps under 0.17 s apart, steps", "steps inside runs of 5+ fast steps, %", "steps per bar: how alike a bar is to the next bar (-1..1)", "bars that repeat an earlier bar's rhythm", "different bar rhythms per 100 bars", "steps per 10 s follow the song's intensity (-1..1)", "rests of 2+ beats, per 100 beats", "on triplet or swung positions, %"]
tags = ("t2_seed", "t2_band10", "t2_band20", "t2_dynhard"); R = {t: json.load(open(f"runs/endtoend_test_{t}.json"))["charts"] for t in tags}
print("runs:", tags, "| human last")
print("  overlap:", " ".join(f"{np.mean([r['f20'] for r in R[t]]):.3f}" for t in tags), "| steps per human step (B-E / Medium / H-C):", " ".join("/".join(f"{np.median([r['n_gen'] / max(r['n_human'], 1) for r in R[t] if r['slot'] in sl]):.2f}" for sl in ((0, 1), (2,), (3, 4))) for t in tags))
print("  charts more than 15% off the human step count:", " ".join(f"{np.mean([abs(r['n_gen'] / max(r['n_human'], 1) - 1) > 0.15 for r in R[t]]):.0%}" for t in tags))
for nm, sl in (("Beginner-Medium", (0, 1, 2)), ("Hard-Challenge", (3, 4))):
    print(" ", nm)
    for k in K:
        print(f"     {k[:52]:52s} " + " ".join(f"{np.nanmean([r['critic']['gen'].get(k, np.nan) for r in R[t] if r['slot'] in sl]):6.2f}" for t in tags) + f" | {np.nanmean([r['critic']['human'].get(k, np.nan) for r in R['t2_seed'] if r['slot'] in sl]):6.2f}")
P
for f in eval_seed_test eval_band10_test eval_band20_test eval_dynhard_test; do .venv/bin/python -W ignore $S/onsets.py test:runs/$f 2>&1 | grep -E "charts \(|Medium|Hard|quarter-note positions without|STRONG" | cut -c1-120 | tr '\n' ' '; echo; done
for f in eval_band10_test eval_band20_test eval_dynhard_test; do echo "$f, release-matched critic: $(.venv/bin/python -W ignore $S/pipe_critic.py keyed c_pipe2 test:runs/$f 2>&1 | grep 'ranks the human' | cut -c1-200)"; done
echo "finished $(date +%H:%M)"
