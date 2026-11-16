#!/bin/bash
# With every chart on its own random draws: (1) the song library and fresh blind pairs - what gets played;
# (2) charts for validation and training songs and a second whole-chart critic trained against them.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
if grep -q Blind songs/ratings.jsonl 2>/dev/null; then echo "blind pairs already rated: left alone"; else
  rm -rf songs/Blind\ 0[1-6] songs/blind_key.json
  .venv/bin/python -W ignore src/blindtest.py make songs=6 levels=6,10 > runs/blind_make.log 2>&1; echo "blind pairs: $(tail -1 runs/blind_make.log | cut -c1-60) $(date +%H:%M)"; fi
t0=$(date +%s); bash $S/rebuild12.sh; echo "library rebuilt $(date +%H:%M), $(( $(date +%s) - t0 )) s"
for f in lib15 dead stamina2; do .venv/bin/python -W ignore $S/$f.py > $S/lib_after19_$f.txt 2>&1; done; echo "library statistics done $(date +%H:%M)"
run() { t0=$(date +%s); .venv/bin/python src/endtoend.py $1 $2 keep=true > runs/e2e_seed_$2.log 2>&1; rm -rf runs/eval_seed_$2; mv songs_eval runs/eval_seed_$2; echo "$2: $(ls runs/eval_seed_$2 | wc -l | tr -d ' ') songs kept $(date +%H:%M), $(( $(date +%s) - t0 )) s"; }
cp runs/endtoend_test_t2_seed.json $S/endtoend_test_seed.json
run 60 val; run 300 train
cp $S/endtoend_test_seed.json runs/endtoend_test.json
.venv/bin/python -W ignore $S/pipe_critic.py train c_pipe2 3000 train:runs/eval_seed_train -- val:runs/eval_seed_val > runs/c_pipe2_train.log 2>&1; tail -7 runs/c_pipe2_train.log | cut -c1-200
.venv/bin/python -W ignore $S/pipe_critic.py keyed c_pipe2 val:runs/eval_seed_val test:runs/eval_seed_test 2>&1 | grep -v -i warn | cut -c1-320
echo "finished $(date +%H:%M)"
