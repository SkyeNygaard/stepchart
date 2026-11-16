#!/bin/bash
# After the library rebuild (one GPU job at a time): our models' charts for the critic to learn from, drafts for the
# "keep the critic's favourite" test, then the two one-draft speed options on the test songs.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue17.sh" > /dev/null; do /bin/sleep 20; done
echo "GPU free $(date +%H:%M)"
.venv/bin/python -W ignore src/critic.py fakes val 100000 mps > runs/critic_fakes_val.log 2>&1; echo "fakes val $(tail -1 runs/critic_fakes_val.log | cut -c1-80) $(date +%H:%M)"
.venv/bin/python -W ignore src/critic.py fakes train 3000 mps > runs/critic_fakes_train.log 2>&1; echo "fakes train $(tail -1 runs/critic_fakes_train.log | cut -c1-80) $(date +%H:%M)"
.venv/bin/python -W ignore $S/rerank.py drafts 8 mps 420 > runs/rerank_drafts.log 2>&1; echo "drafts $(tail -1 runs/rerank_drafts.log | cut -c1-80) $(date +%H:%M)"
cp runs/endtoend_test.json $S/endtoend_test_r16.json
run() { tag=$1; shift; a=$(date +%s); .venv/bin/python src/endtoend.py 62 test "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json; echo "done $tag in $(( $(date +%s) - a )) s $(date +%H:%M)"; }
run dnone bars_dial=none
run ddirect bars_dial=direct
cp $S/endtoend_test_r16.json runs/endtoend_test.json
echo "finished $(date +%H:%M)"
