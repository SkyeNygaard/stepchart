#!/bin/bash
# After queue37: the whole-chart critic with the release held equal - every song written in the style of the release
# its human chart is from (pack=own), so "newest release against older ones" cannot be what the critic learns.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue3[567].sh" > /dev/null; do /bin/sleep 20; done
cp runs/endtoend_test.json $S/endtoend_test_keep3.json
run() { t0=$(date +%s); .venv/bin/python src/endtoend.py $1 $2 keep=true pack=own > runs/e2e_own_$2.log 2>&1; rm -rf runs/eval_own_$2; mv songs_eval runs/eval_own_$2; echo "$2: $(ls runs/eval_own_$2 | wc -l | tr -d ' ') songs kept $(date +%H:%M), $(( $(date +%s) - t0 )) s"; }
run 62 test; cp runs/endtoend_test.json runs/endtoend_test_t2_own.json; cp $S/endtoend_test_keep3.json runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_seed t2_own 2>&1 | grep -v -i warn
.venv/bin/python -W ignore $S/onsets.py test:runs/eval_own_test 2>&1 | grep -E "charts \(|Beginner|Medium|Hard|STRONG|quarter-note positions without|eighth positions without" | cut -c1-150
.venv/bin/python -W ignore $S/openings.py test:runs/eval_own_test 2>&1 | grep -v -i warn | cut -c1-420
echo "the second whole-chart critic (default release) on these charts: $(.venv/bin/python -W ignore $S/pipe_critic.py keyed c_pipe2 test:runs/eval_own_test 2>&1 | grep 'ranks the human' | cut -c1-200)"
echo "part one finished $(date +%H:%M)"
run 60 val; run 300 train
.venv/bin/python -W ignore $S/pipe_critic.py train c_pipe3 3000 train:runs/eval_own_train -- val:runs/eval_own_val > runs/c_pipe3_train.log 2>&1; tail -7 runs/c_pipe3_train.log | cut -c1-200
.venv/bin/python -W ignore $S/pipe_critic.py keyed c_pipe3 val:runs/eval_own_val test:runs/eval_own_test 2>&1 | grep -v -i warn | cut -c1-320
echo "finished $(date +%H:%M)"
