#!/bin/bash
# After queue19: (1) can a critic tell human charts from the same charts with only the freeze lengths redrawn by the new
# length model h1? (2) the whole pipeline on the 54 test songs with h1 in place of the arrow model's own length guess.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue19.sh" > /dev/null; do /bin/sleep 20; done
echo "GPU free $(date +%H:%M)"
.venv/bin/python -W ignore src/critic.py train --name c_len --kinds len_h1 --steps 5000 --eval-every 1000 > runs/c_len_train.log 2>&1; echo "c_len: $(tail -1 runs/c_len_train.log | cut -c1-360) $(date +%H:%M)"
cp runs/endtoend_test.json $S/endtoend_test_hfit2.json
.venv/bin/python src/endtoend.py 62 test keep=true hold_model=h1 > runs/e2e_t2_h1.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_h1.json
mkdir -p runs/eval_h1; for d in songs_eval/*/; do n=$(basename "$d"); mkdir -p "runs/eval_h1/$n" && cp "$d"/*.sm "$d"/info.json "runs/eval_h1/$n/" 2>/dev/null; done
cp $S/endtoend_test_hfit2.json runs/endtoend_test.json; echo "run done $(date +%H:%M)"
.venv/bin/python -W ignore $S/judge_fair.py test t2_hfit2 t2_h1 2>&1 | grep -v -i warn
.venv/bin/python -W ignore $S/craft_checks.py same 2>&1 | grep -v -i "warn\|pkg_res\|__import__\|^levels" | cut -c1-110
for c in c_gen2 c_dmg; do for f in eval_hfit2 eval_h1; do echo "$c on $f: $(.venv/bin/python -W ignore src/critic.py pipeline $c runs/$f 2>&1 | tr -d '\n' | cut -c1-330)"; done; done
echo "finished $(date +%H:%M)"
