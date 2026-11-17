#!/bin/bash
# The arrow writer's look-back as a window that grows to 192 steps and restarts from its newer 96 (arrows_grow), instead
# of the last 96 sliding by one: the form that lets the network keep its earlier work. (1) identity with the switch off:
# 8 test songs against the four-draft run. (2) seeds 0-2 with it on, against the four-draft seeds (same rhythm, so the
# steps are the same and only the arrows differ).
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
keep=$S/endtoend_test_keep18.json; cp runs/endtoend_test_t2_d4s0.json $keep
.venv/bin/python src/endtoend.py 8 test keep=true > runs/e2e_t2_ident.log 2>&1 || { echo "identity run FAILED: $(tail -1 runs/e2e_t2_ident.log | cut -c1-200)"; cp $keep runs/endtoend_test.json; exit 1; }
same=0; diff=0; for d in songs_eval/*/; do n=$(basename "$d"); [ -f "runs/eval_d4s0_test/$n/$n.sm" ] || continue; if cmp -s "$d$n.sm" "runs/eval_d4s0_test/$n/$n.sm"; then same=$((same+1)); else diff=$((diff+1)); echo "differs: $n"; fi; done
cp $keep runs/endtoend_test.json; rm -rf songs_eval; echo "identity with the switch off: $same identical, $diff different ($(date +%H:%M))"
if [ $diff -ne 0 ] || [ $same -lt 5 ]; then echo "STOPPED"; exit 1; fi
one() { tag=$1; shift; .venv/bin/python src/endtoend.py 62 test keep=true "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-160)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; echo "$tag done $(date +%H:%M)"; }
for k in 0 1 2; do one grows$k arrows_grow=true seed=$k; done
cp $keep runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_d4s0 t2_d4s1 t2_d4s2 t2_grows0 t2_grows1 t2_grows2 2>&1 | grep -v -i "warn\|pkg_res"
.venv/bin/python -W ignore - <<'P'
import json, numpy as np
G = {"sliding 96 (now)": ("d4s0", "d4s1", "d4s2"), "grows to 192": ("grows0", "grows1", "grows2")}; R = {t: json.load(open(f"runs/endtoend_test_t2_{t}.json"))["charts"] for ts in G.values() for t in ts}
arrowish = lambda k: any(w in k for w in ("arrows", "double", "crossed", "twisted", "same-panel", "jump", "foot", "holds", "back-and-forth", "four different", "jumps and freezes", "freeze", "panel", "Left", "Down", "Up", "Right"))
K = sorted(k for k in R["d4s0"][0]["critic"]["gen"] if arrowish(k) and k in R["d4s0"][0]["critic"]["human"])
print("arrow-side counts;", " | ".join(G), "| human"); print("  overlap (the steps are the same, so this must not move): " + " | ".join(" ".join(f"{np.mean([r['f20'] for r in R[t]]):.3f}" for t in ts) for ts in G.values()))
for nm, sl in (("up to Medium", (0, 1, 2)), ("Hard up", (3, 4))):
    for k in K:
        v = {m: [np.nanmean([r["critic"]["gen"].get(k, np.nan) for r in R[t] if r["slot"] in sl]) for t in ts] for m, ts in G.items()}
        print(f"  {nm[:12]:12s} {k[:52]:52s} " + " | ".join(" ".join(f"{x:6.2f}" for x in v[m]) + f" (mean {np.mean(v[m]):.2f})" for m in G) + f" | {np.nanmean([r['critic']['human'].get(k, np.nan) for r in R['d4s0'] if r['slot'] in sl]):.2f}")
P
for f in grows0 grows1 grows2; do echo "$f, whole-chart critic round 2: $(.venv/bin/python -W ignore $S/pipe_critic.py keyed c_pipe2 test:runs/eval_${f}_test 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
.venv/bin/python -W ignore $S/small_gaps.py runs/eval_d4s0_test runs/eval_grows0_test runs/eval_grows1_test 2>&1 | grep -v -i warn | cut -c1-420
echo "finished $(date +%H:%M)"
