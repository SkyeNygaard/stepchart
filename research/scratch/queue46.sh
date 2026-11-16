#!/bin/bash
# (1) identity on the first 8 test songs after removing the repeat-bonus code and putting the hard-level push switch
#     back: must equal the 7:56 am baseline's files; STOP if not. (2) the intensity push OFF from Hard up, seeds 0-2.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
cp runs/endtoend_test_t2_seed.json $S/endtoend_test_keep10.json
.venv/bin/python src/endtoend.py 8 test keep=true > runs/e2e_t2_same3.log 2>&1 || { echo "identity run FAILED: $(tail -1 runs/e2e_t2_same3.log | cut -c1-200)"; cp $S/endtoend_test_keep10.json runs/endtoend_test.json; exit 1; }
same=0; diff=0; for d in songs_eval/*/; do n=$(basename "$d"); [ -f "runs/eval_seed_test/$n/$n.sm" ] || continue; if cmp -s "$d$n.sm" "runs/eval_seed_test/$n/$n.sm"; then same=$((same+1)); else diff=$((diff+1)); echo "differs: $n"; fi; done
echo "identity, songs checked: $same identical, $diff different ($(date +%H:%M))"
if [ $diff -ne 0 ] || [ $same -lt 5 ]; then cp $S/endtoend_test_keep10.json runs/endtoend_test.json; echo "STOPPED: identity failed"; exit 1; fi
one() { tag=$1; shift; .venv/bin/python src/endtoend.py 62 test keep=true "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-160)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; echo "$tag done $(date +%H:%M)"; }
one push0s0 dynamics_hard=0 seed=0; one push0s1 dynamics_hard=0 seed=1; one push0s2 dynamics_hard=0 seed=2
cp $S/endtoend_test_keep10.json runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_seed t2_seed1 t2_seed2 t2_push0s0 t2_push0s1 t2_push0s2 2>&1 | grep -v -i "warn\|pkg_res"
.venv/bin/python -W ignore $S/counts.py now=seed,seed1,seed2 "push off from Hard up=push0s0,push0s1,push0s2" 2>&1 | grep -v pkg_resources
for f in eval_push0s0_test eval_push0s1_test eval_push0s2_test; do echo "$f, whole-chart critic round 2: $(.venv/bin/python -W ignore $S/pipe_critic.py keyed c_pipe2 test:runs/$f 2>&1 | grep 'ranks the human' | cut -c1-200)"; done
for f in eval_seed_test eval_push0s0_test; do .venv/bin/python -W ignore $S/onsets.py test:runs/$f 2>&1 | grep -E "charts \(|Medium|Hard|quarter-note positions without|STRONG" | cut -c1-118 | tr '\n' ' '; echo; done
echo "finished $(date +%H:%M)"
