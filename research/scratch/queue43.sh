#!/bin/bash
# Everything that the 10:09 bug spoiled or stopped, again, in one go (generate.py fixed 10:41, checked on one song):
# (1) the repeat extra, model alone; (2) the test songs with the sound-only rule on; (3) the draft picker's band at 10% and
# 20%, and the push at 1.0 from Hard up - all seed 0 against t2_seed; (4) b8 in the pipeline on seeds 0, 1, 2.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
.venv/bin/python -W ignore $S/again.py mps 0.5 1.0 1.5 2>&1 | grep -v "level .* of each song" | cut -c1-420; echo "== repeat probe done $(date +%H:%M)"
cp runs/endtoend_test_t2_seed.json $S/endtoend_test_keep7.json
one() { .venv/bin/python src/endtoend.py 62 test keep=true $2 > runs/e2e_t2_$1.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$1.json || { echo "$1 FAILED: $(tail -1 runs/e2e_t2_$1.log | cut -c1-160)"; return; }; rm -rf runs/eval_$1_test; mv songs_eval runs/eval_$1_test; echo "$1 done $(date +%H:%M)"; }
one honest "honest=true"; one band10 "bars_band=0.1"; one band20 "bars_band=0.2"; one dynhard "dynamics_hard=1.0"
cp $S/endtoend_test_keep7.json runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_seed t2_seed1 t2_seed2 t2_honest t2_band10 t2_band20 t2_dynhard 2>&1 | grep -v -i warn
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
A = {t: {(r["id"], r["slot"]): r for r in json.load(open(f"runs/endtoend_test_t2_{t}.json"))["charts"]} for t in ("seed", "seed1", "seed2", "honest")}
common = set.intersection(*[set(v) for v in A.values()]); print("rule on: charts written", len(A["honest"]), "| in common with the rule-off seeds", len(common))
for nm, sl in (("all", (0, 1, 2, 3, 4)), ("Beginner-Easy", (0, 1)), ("Medium", (2,)), ("Hard-Challenge", (3, 4))):
    ks = [k for k in common if k[1] in sl]; print(f"  {nm:15s} {len(ks):3d} common charts: overlap rule off " + " ".join(f"{np.mean([A[t][k]['f20'] for k in ks]):.3f}" for t in ("seed", "seed1", "seed2")) + f" | rule on {np.mean([A['honest'][k]['f20'] for k in ks]):.3f}")
for k in ("on 16th notes, %", "different bar rhythms per 100 bars", "bars that repeat an earlier bar's rhythm"):
    for nm, sl in (("B-M", (0, 1, 2)), ("H-C", (3, 4))):
        ks = [c for c in common if c[1] in sl]; print(f"  {nm} {k[:44]:44s} human {np.nanmean([A['seed'][c]['critic']['human'].get(k, np.nan) for c in ks]):6.2f} | off " + " ".join(f"{np.nanmean([A[t][c]['critic']['gen'].get(k, np.nan) for c in ks]):6.2f}" for t in ("seed", "seed1", "seed2")) + f" | on {np.nanmean([A['honest'][c]['critic']['gen'].get(k, np.nan) for c in ks]):6.2f}")
P
for f in eval_seed_test eval_honest_test eval_band10_test eval_band20_test eval_dynhard_test; do .venv/bin/python -W ignore $S/onsets.py test:runs/$f 2>&1 | grep -E "charts \(|Medium|Hard|quarter-note positions without|STRONG" | cut -c1-118 | tr '\n' ' '; echo; done
for f in eval_honest_test eval_band10_test eval_band20_test eval_dynhard_test; do echo "$f, whole-chart critic (default release): $(.venv/bin/python -W ignore $S/pipe_critic.py keyed c_pipe2 test:runs/$f 2>&1 | grep 'ranks the human' | cut -c1-200)"; done
echo "== trials done $(date +%H:%M)"
for k in 0 1 2; do .venv/bin/python src/endtoend.py 62 test bars=b8 seed=$k > runs/e2e_t2_b8s$k.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_b8s$k.json; echo "b8 seed $k done $(date +%H:%M)"; done
cp $S/endtoend_test_keep7.json runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_seed t2_seed1 t2_seed2 t2_b8s0 t2_b8s1 t2_b8s2 2>&1 | grep -v -i warn
.venv/bin/python -W ignore - <<'P'
import json, numpy as np
K = ["bars that repeat an earlier bar's rhythm", "different bar rhythms per 100 bars", "bars filled by the chart's 4 favourite bar rhythms, %", "on 16th notes, %", "on triplet or swung positions, %", "longest run of steps under 0.17 s apart, steps", "steps per bar: how alike a bar is to the next bar (-1..1)"]
G = {"b5": ("t2_seed", "t2_seed1", "t2_seed2"), "b8": ("t2_b8s0", "t2_b8s1", "t2_b8s2")}; R = {t: json.load(open(f"runs/endtoend_test_{t}.json"))["charts"] for ts in G.values() for t in ts}
print("b8 again, three seeds each: b5 runs | b8 runs | human"); print("  overlap:", " | ".join(" ".join(f"{np.mean([r['f20'] for r in R[t]]):.3f}" for t in ts) for ts in G.values()))
for nm, sl in (("Beginner-Medium", (0, 1, 2)), ("Hard-Challenge", (3, 4))):
    for k in K:
        v = {m: [np.nanmean([r["critic"]["gen"].get(k, np.nan) for r in R[t] if r["slot"] in sl]) for t in ts] for m, ts in G.items()}
        print(f"  {nm[:4]} {k[:46]:46s} " + " | ".join(" ".join(f"{x:6.2f}" for x in v[m]) + f" (mean {np.mean(v[m]):.2f})" for m in G) + f" | {np.nanmean([r['critic']['human'].get(k, np.nan) for r in R['t2_seed'] if r['slot'] in sl]):.2f}")
P
echo "finished $(date +%H:%M)"
