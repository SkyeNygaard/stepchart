#!/bin/bash
# After queue33: every chart with its own random draws (seed = song title and level). (1) the 54 test songs, kept;
# (2) do charts still open alike; (3) the first whole-chart critic on them; (4) new charts for validation and training
# songs and a second whole-chart critic trained against them (the first one's fall would flatter the fix).
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue33.sh" > /dev/null; do /bin/sleep 20; done
run() { t0=$(date +%s); .venv/bin/python src/endtoend.py $1 $2 keep=true > runs/e2e_seed_$2.log 2>&1; rm -rf runs/eval_seed_$2; mv songs_eval runs/eval_seed_$2; echo "$2: $(ls runs/eval_seed_$2 | wc -l | tr -d ' ') songs kept $(date +%H:%M), $(( $(date +%s) - t0 )) s"; }
run 62 test; cp runs/endtoend_test.json runs/endtoend_test_t2_seed.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_fast t2_seed 2>&1 | grep -v -i warn
.venv/bin/python -W ignore $S/openings.py test:runs/eval_pipe_test 2>&1 | grep -v -i warn | cut -c1-420
.venv/bin/python -W ignore $S/openings.py test:runs/eval_seed_test 2>&1 | grep -v -i warn | cut -c1-420
echo "the first whole-chart critic on the new test charts:"; .venv/bin/python -W ignore $S/pipe_critic.py keyed c_pipe test:runs/eval_seed_test 2>&1 | grep -v -i warn | cut -c1-200 | head -5
echo "part one finished $(date +%H:%M)"
run 60 val; run 300 train
.venv/bin/python -W ignore $S/pipe_critic.py train c_pipe2 3000 train:runs/eval_seed_train -- val:runs/eval_seed_val > runs/c_pipe2_train.log 2>&1; tail -7 runs/c_pipe2_train.log | cut -c1-200
.venv/bin/python -W ignore $S/pipe_critic.py keyed c_pipe2 val:runs/eval_seed_val test:runs/eval_seed_test 2>&1 | grep -v -i warn | cut -c1-320
echo "finished $(date +%H:%M)"
