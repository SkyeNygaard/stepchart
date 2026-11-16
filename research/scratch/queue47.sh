#!/bin/bash
# b9: the half-bar rhythm model told the step count. (1) identity on 8 test songs (the new input is off for b5): STOP
# if any file differs. (2) train b9 (9 min). (3) b5 and b9 alone on validation charts. (4) whole pipeline, one draft:
# b9 on seeds 0-2, and b5 with one draft on the same seeds as the clean reference. (5) scores.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
cp runs/endtoend_test_t2_seed.json $S/endtoend_test_keep11.json
.venv/bin/python src/endtoend.py 8 test keep=true > runs/e2e_t2_same4.log 2>&1 || { echo "identity run FAILED: $(tail -1 runs/e2e_t2_same4.log | cut -c1-200)"; cp $S/endtoend_test_keep11.json runs/endtoend_test.json; exit 1; }
same=0; diff=0; for d in songs_eval/*/; do n=$(basename "$d"); [ -f "runs/eval_seed_test/$n/$n.sm" ] || continue; if cmp -s "$d$n.sm" "runs/eval_seed_test/$n/$n.sm"; then same=$((same+1)); else diff=$((diff+1)); echo "differs: $n"; fi; done
echo "identity, songs checked: $same identical, $diff different ($(date +%H:%M))"
cp $S/endtoend_test_keep11.json runs/endtoend_test.json
if [ $diff -ne 0 ] || [ $same -lt 5 ]; then echo "STOPPED: identity failed"; exit 1; fi
.venv/bin/python -W ignore $S/b6.py tune b9 4000 spb_in=true > runs/b9_train.log 2>&1 || { echo "training FAILED: $(tail -2 runs/b9_train.log | cut -c1-300)"; exit 1; }
grep "^step" runs/b9_train.log | cut -c1-110; echo "== trained $(date +%H:%M)"
.venv/bin/python -W ignore $S/dens_check.py mps b5 b9 2>&1 | grep -v "pkg_resources\|level .* of each song" | cut -c1-330; echo "== alone done $(date +%H:%M)"
one() { tag=$1; shift; .venv/bin/python src/endtoend.py 62 test keep=true "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-160)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; echo "$tag done $(date +%H:%M)"; }
for k in 0 1 2; do one b9s$k bars=b9 bars_dial=none seed=$k; done
for k in 0 1 2; do one ones$k bars_dial=none seed=$k; done
cp $S/endtoend_test_keep11.json runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_seed t2_seed1 t2_seed2 t2_ones0 t2_ones1 t2_ones2 t2_b9s0 t2_b9s1 t2_b9s2 2>&1 | grep -v -i "warn\|pkg_res"
.venv/bin/python -W ignore $S/counts.py "now (8 drafts)=seed,seed1,seed2" "one draft b5=ones0,ones1,ones2" "one draft b9 told the count=b9s0,b9s1,b9s2" 2>&1 | grep -v pkg_resources
.venv/bin/python -W ignore - <<'P'
import json, numpy as np
off = {"5208_0087", "9604_0007", "9778_0090", "5208_0056"}
for nm, ts in (("now (8 drafts)", ("seed", "seed1", "seed2")), ("one draft b5", ("ones0", "ones1", "ones2")), ("one draft b9", ("b9s0", "b9s1", "b9s2"))):
    out = []
    for t in ts:
        R = [r for r in json.load(open(f"runs/endtoend_test_t2_{t}.json"))["charts"] if r["id"] not in off]; lr = np.array([abs(np.log(r["n_gen"] / max(r["n_human"], 1))) for r in R]); sl = np.array([r["slot"] for r in R])
        out.append(f"{np.mean(lr > np.log(1.15)):.0%} ({np.mean(lr[sl <= 1] > np.log(1.15)):.0%}/{np.mean(lr[sl == 2] > np.log(1.15)):.0%}/{np.mean(lr[sl >= 3] > np.log(1.15)):.0%})")
    print(f"  {nm:16s} charts more than 15% off the human step count, all (B-E/Medium/H-C): " + "  ".join(out))
P
for f in ones0 ones1 ones2 b9s0 b9s1 b9s2; do echo "$f, whole-chart critic round 2: $(.venv/bin/python -W ignore $S/pipe_critic.py keyed c_pipe2 test:runs/eval_${f}_test 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
for f in eval_seed_test eval_ones0_test eval_b9s0_test; do .venv/bin/python -W ignore $S/onsets.py test:runs/$f 2>&1 | grep -E "charts \(|Medium|Hard|quarter-note positions without" | cut -c1-118 | tr '\n' ' '; echo; done
grep -h "songs, .* charts generated\|seconds\|took" runs/e2e_t2_b9s0.log runs/e2e_t2_same2.log | cut -c1-160 | head -4
echo "finished $(date +%H:%M)"
