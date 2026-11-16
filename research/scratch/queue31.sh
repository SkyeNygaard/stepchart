#!/bin/bash
# Whole-chart critic: the pipeline's charts for training, validation and test songs (kept), a critic trained to tell
# them from the human charts, and what it keys on.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
[ -f runs/endtoend_val.json ] && cp -n runs/endtoend_val.json $S/endtoend_val_before.json
run() { t0=$(date +%s); .venv/bin/python src/endtoend.py $1 $2 keep=true > runs/e2e_pipe_$2.log 2>&1; rm -rf runs/eval_pipe_$2; mv songs_eval runs/eval_pipe_$2; echo "$2: $(ls runs/eval_pipe_$2 | wc -l | tr -d ' ') songs kept $(date +%H:%M), $(( $(date +%s) - t0 )) s"; }
run 62 test; run 60 val; run 300 train
.venv/bin/python -W ignore $S/judge_fair.py test t2_h1sj t2_fast 2>/dev/null | tail -1
for c in c_dmg c_gen3; do echo "$c on the new kept test charts: $(.venv/bin/python -W ignore src/critic.py pipeline $c runs/eval_pipe_test 2>&1 | tr -d '\n' | cut -c1-200)"; done
.venv/bin/python -W ignore $S/pipe_critic.py train c_pipe 3000 train:runs/eval_pipe_train -- val:runs/eval_pipe_val > runs/c_pipe_train.log 2>&1; tail -7 runs/c_pipe_train.log | cut -c1-200
.venv/bin/python -W ignore $S/pipe_critic.py keyed c_pipe val:runs/eval_pipe_val test:runs/eval_pipe_test 2>&1 | grep -v -i warn | cut -c1-320
echo "finished $(date +%H:%M)"
