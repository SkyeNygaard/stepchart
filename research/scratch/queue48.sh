#!/bin/bash
# Is the baseline's judge (0.663, 0.652, 0.629) a low draw? Three more generations of the ADOPTED settings, seeds 3-5.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
cp runs/endtoend_test_t2_seed.json $S/endtoend_test_keep12.json
one() { tag=$1; shift; .venv/bin/python src/endtoend.py 62 test keep=true "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-160)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; echo "$tag done $(date +%H:%M)"; }
for k in 3 4 5; do one seed$k seed=$k; done
cp $S/endtoend_test_keep12.json runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_seed t2_seed1 t2_seed2 t2_seed3 t2_seed4 t2_seed5 2>&1 | grep -v -i "warn\|pkg_res"
for f in seed3 seed4 seed5; do echo "$f, whole-chart critic round 2: $(.venv/bin/python -W ignore $S/pipe_critic.py keyed c_pipe2 test:runs/eval_${f}_test 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
.venv/bin/python -W ignore $S/counts.py "seeds 0-2=seed,seed1,seed2" "seeds 3-5=seed3,seed4,seed5" 2>&1 | grep -v pkg_resources
echo "finished $(date +%H:%M)"
