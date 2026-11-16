#!/bin/bash
# After queue24: the whole pipeline on the 54 test songs with the freeze-length model AND each chart's jump / freeze share
# drawn from the human spread (runs/style_q.json) instead of the difficulty's average.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue24.sh" > /dev/null; do /bin/sleep 20; done
echo "GPU free $(date +%H:%M)"
cp runs/endtoend_test.json $S/endtoend_test_hfit2.json
.venv/bin/python src/endtoend.py 62 test keep=true hold_model=h1 "arrow_style_q=$(cat runs/style_q.json)" > runs/e2e_t2_h1s.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_h1s.json
mkdir -p runs/eval_h1s; for d in songs_eval/*/; do n=$(basename "$d"); mkdir -p "runs/eval_h1s/$n" && cp "$d"/*.sm "$d"/info.json "runs/eval_h1s/$n/" 2>/dev/null; done
cp $S/endtoend_test_hfit2.json runs/endtoend_test.json; echo "run done $(date +%H:%M)"
.venv/bin/python -W ignore $S/judge_fair.py test t2_hfit2 t2_h1 t2_h1s 2>&1 | grep -v -i warn
.venv/bin/python $S/shares.py t2_hfit2 t2_h1 t2_h1s | cut -c1-330
.venv/bin/python -W ignore $S/spread.py t2_hfit2 t2_h1 t2_h1s 2>&1 | grep -v -i warn | cut -c1-300
for c in c_gen2 c_dmg; do echo "$c on eval_h1s: $(.venv/bin/python -W ignore src/critic.py pipeline $c runs/eval_h1s 2>&1 | tr -d '\n' | cut -c1-330)"; done
echo "finished $(date +%H:%M)"
