#!/bin/bash
# After queue43: is today's code, all trial switches off, still the generator that wrote the baseline (t2_seed, 7:56 am)?
# The first songs of the test set again, seed 0; their chart files must be the same, byte for byte.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue43.sh" > /dev/null; do /bin/sleep 20; done
cp runs/endtoend_test.json $S/endtoend_test_keep8.json
.venv/bin/python src/endtoend.py 62 test keep=true > runs/e2e_t2_same.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_same.json; rm -rf runs/eval_same_test; mv songs_eval runs/eval_same_test
cp $S/endtoend_test_keep8.json runs/endtoend_test.json
same=0; diff=0; for d in runs/eval_same_test/*/; do n=$(basename "$d"); if cmp -s "$d$n.sm" "runs/eval_seed_test/$n/$n.sm"; then same=$((same+1)); else diff=$((diff+1)); echo "differs: $n"; fi; done
echo "chart files identical to the 7:56 am baseline: $same; different: $diff"
.venv/bin/python -W ignore $S/judge_fair.py test t2_seed t2_same 2>&1 | grep -v -i warn | tail -2
echo "finished $(date +%H:%M)"
