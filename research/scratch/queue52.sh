#!/bin/bash
# Four rhythm drafts a level instead of eight (asked for levels -1, 0, +1, +3 around the level), seeds 0-2, with the
# small tracker (the setting now), against the three small-tracker seeds of 14:34-14:45 (eight drafts).
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
keep=$S/endtoend_test_keep16.json; cp runs/endtoend_test.json $keep
one() { tag=$1; shift; .venv/bin/python src/endtoend.py 62 test keep=true "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-160)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; echo "$tag done $(date +%H:%M)"; }
for k in 0 1 2; do one d4s$k "bars_asks=[-1,0,1,3]" seed=$k; done
cp $keep runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_smalls0 t2_smalls1 t2_smalls2 t2_d4s0 t2_d4s1 t2_d4s2 2>&1 | grep -v -i "warn\|pkg_res"
.venv/bin/python -W ignore - <<'P'
import json, numpy as np
K = ["bars that repeat an earlier bar's rhythm", "different bar rhythms per 100 bars", "bars filled by the chart's 4 favourite bar rhythms, %", "steps per bar: how alike a bar is to the next bar (-1..1)", "steps per 10 s follow the song's intensity (-1..1)", "on 16th notes, %", "on triplet or swung positions, %", "longest run of steps under 0.17 s apart, steps", "steps inside runs of 5+ fast steps, %", "rests of 2+ beats, per 100 beats"]
G = {"eight drafts": ("smalls0", "smalls1", "smalls2"), "four drafts": ("d4s0", "d4s1", "d4s2")}; R = {t: json.load(open(f"runs/endtoend_test_t2_{t}.json"))["charts"] for ts in G.values() for t in ts}
print("all 54 songs (53 of them at the human's tempo with this tracker);", " | ".join(G), "| human")
print("  overlap: " + " | ".join(" ".join(f"{np.mean([r['f20'] for r in R[t]]):.3f}" for t in ts) for ts in G.values()))
print("  steps per human step, typical (B-E / Medium / H-C): " + " | ".join(" ".join("/".join(f"{np.median([r['n_gen'] / max(r['n_human'], 1) for r in R[t] if r['slot'] in sl]):.2f}" for sl in ((0, 1), (2,), (3, 4))) for t in ts) for ts in G.values()))
print("  charts more than 15% off the human step count: " + " | ".join(" ".join(f"{np.mean([abs(np.log(r['n_gen'] / max(r['n_human'], 1))) > np.log(1.15) for r in R[t]]):.0%}" for t in ts) for ts in G.values()))
for nm, sl in (("up to Medium", (0, 1, 2)), ("Hard up", (3, 4))):
    for k in K:
        v = {m: [np.nanmean([r["critic"]["gen"].get(k, np.nan) for r in R[t] if r["slot"] in sl]) for t in ts] for m, ts in G.items()}
        print(f"  {nm[:12]:12s} {k[:44]:44s} " + " | ".join(" ".join(f"{x:6.2f}" for x in v[m]) + f" (mean {np.mean(v[m]):.2f})" for m in G) + f" | {np.nanmean([r['critic']['human'].get(k, np.nan) for r in R['smalls0'] if r['slot'] in sl]):.2f}")
P
for f in d4s0 d4s1 d4s2; do echo "$f, whole-chart critic round 2: $(.venv/bin/python -W ignore $S/pipe_critic.py keyed c_pipe2 test:runs/eval_${f}_test 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
grep -h "charts generated" runs/e2e_t2_d4s0.log | head -1; ls -la --time-style=+%H:%M:%S runs/e2e_t2_d4s0.log runs/e2e_t2_smalls0.log 2>/dev/null | cut -c30-120
echo "finished $(date +%H:%M)"
