#!/bin/bash
# (1) identity: today's code (beat-jump correction redone, two trial switches removed, repeat bonus wired but off) must
#     write the 7:56 am baseline's chart files, all 54. If not, STOP. (2) the repeat bonus at 0.4 on seeds 0, 1, 2.
# (3) freezes on drum hits no longer discouraged (inst_bias 4th value 0), seed 0: jumps that also start a freeze.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
cp runs/endtoend_test_t2_seed.json $S/endtoend_test_keep9.json
one() { tag=$1; shift; .venv/bin/python src/endtoend.py 62 test keep=true "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-160)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; echo "$tag done $(date +%H:%M)"; }
one same2 || exit 1
same=0; diff=0; for d in runs/eval_same2_test/*/; do n=$(basename "$d"); if cmp -s "$d$n.sm" "runs/eval_seed_test/$n/$n.sm"; then same=$((same+1)); else diff=$((diff+1)); echo "differs: $n"; fi; done
echo "chart files identical to the 7:56 am baseline: $same; different: $diff"
if [ $diff -ne 0 ]; then cp $S/endtoend_test_keep9.json runs/endtoend_test.json; echo "STOPPED: identity failed"; exit 1; fi
one again4s0 bars_again=0.4 seed=0; one again4s1 bars_again=0.4 seed=1; one again4s2 bars_again=0.4 seed=2
one freeze0 "inst_bias=[0.6,-1.0,0.6,0,0.25]"
cp $S/endtoend_test_keep9.json runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_seed t2_seed1 t2_seed2 t2_again4s0 t2_again4s1 t2_again4s2 t2_freeze0 2>&1 | grep -v -i warn
.venv/bin/python -W ignore - <<'P'
import json, numpy as np
K = ["bars that repeat an earlier bar's rhythm", "different bar rhythms per 100 bars", "bars filled by the chart's 4 favourite bar rhythms, %", "on 16th notes, %", "on triplet or swung positions, %", "longest run of steps under 0.17 s apart, steps", "steps inside runs of 5+ fast steps, %", "steps per bar: how alike a bar is to the next bar (-1..1)", "steps per 10 s follow the song's intensity (-1..1)", "rests of 2+ beats, per 100 beats"]
G = {"now": ("t2_seed", "t2_seed1", "t2_seed2"), "bonus 0.4": ("t2_again4s0", "t2_again4s1", "t2_again4s2")}; R = {t: json.load(open(f"runs/endtoend_test_{t}.json"))["charts"] for ts in G.values() for t in ts}
print("repeat bonus 0.4, three seeds each: now | with the bonus | human")
print("  overlap:", " | ".join(" ".join(f"{np.mean([r['f20'] for r in R[t]]):.3f}" for t in ts) for ts in G.values()))
print("  steps per human step (B-E / Medium / H-C):", " | ".join(" ".join("/".join(f"{np.median([r['n_gen'] / max(r['n_human'], 1) for r in R[t] if r['slot'] in sl]):.2f}" for sl in ((0, 1), (2,), (3, 4))) for t in ts) for ts in G.values()))
for nm, sl in (("Beginner-Medium", (0, 1, 2)), ("Hard-Challenge", (3, 4))):
    for k in K:
        v = {m: [np.nanmean([r["critic"]["gen"].get(k, np.nan) for r in R[t] if r["slot"] in sl]) for t in ts] for m, ts in G.items()}
        print(f"  {nm[:4]} {k[:46]:46s} " + " | ".join(" ".join(f"{x:6.2f}" for x in v[m]) + f" (mean {np.mean(v[m]):.2f})" for m in G) + f" | {np.nanmean([r['critic']['human'].get(k, np.nan) for r in R['t2_seed'] if r['slot'] in sl]):.2f}")
P
for f in eval_again4s0_test eval_again4s1_test eval_again4s2_test eval_freeze0_test; do echo "$f, whole-chart critic round 2: $(.venv/bin/python -W ignore $S/pipe_critic.py keyed c_pipe2 test:runs/$f 2>&1 | grep 'ranks the human' | cut -c1-200)"; done
for f in eval_seed_test eval_again4s0_test; do .venv/bin/python -W ignore $S/onsets.py test:runs/$f 2>&1 | grep -E "charts \(|Medium|Hard|quarter-note positions without|STRONG" | cut -c1-118 | tr '\n' ' '; echo; done
.venv/bin/python -W ignore $S/small_gaps.py runs/eval_seed_test runs/eval_freeze0_test runs/eval_again4s0_test 2>&1 | grep -v -i warn | cut -c1-420
.venv/bin/python -W ignore - <<'P'
import json, numpy as np
R = {t: json.load(open(f"runs/endtoend_test_t2_{t}.json"))["charts"] for t in ("seed", "freeze0")}
ks = sorted({k for r in R["seed"] for k in r["critic"]["gen"] if any(w in k.lower() for w in ("freeze", "hold", "jump"))})
for nm, sl in (("Beginner-Medium", (0, 1, 2)), ("Hard-Challenge", (3, 4))):
    for k in ks: print(f"  {nm[:4]} {k[:60]:60s} now {np.nanmean([r['critic']['gen'].get(k, np.nan) for r in R['seed'] if r['slot'] in sl]):6.2f} | no freeze penalty on drum hits {np.nanmean([r['critic']['gen'].get(k, np.nan) for r in R['freeze0'] if r['slot'] in sl]):6.2f} | human {np.nanmean([r['critic']['human'].get(k, np.nan) for r in R['seed'] if r['slot'] in sl]):6.2f}")
P
echo "finished $(date +%H:%M)"
