#!/bin/bash
# The re-weighted freeze lengths again, with their own weights at levels 1-5 (ends on the next step x0.3, past it x0.15), whole pipeline, charts kept.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
cp runs/endtoend_test.json $S/endtoend_test_dyn20.json
.venv/bin/python src/endtoend.py 62 test keep=true hold_temp=1.0 "hold_fit=[2,0.45]" "hold_fit_easy=[0.3,0.15]" > runs/e2e_t2_hfit2.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_hfit2.json
mkdir -p runs/eval_hfit2; for d in songs_eval/*/; do n=$(basename "$d"); mkdir -p "runs/eval_hfit2/$n" && cp "$d"/*.sm "$d"/info.json "runs/eval_hfit2/$n/" 2>/dev/null; done
cp $S/endtoend_test_dyn20.json runs/endtoend_test.json; echo "run done $(date +%H:%M)"
.venv/bin/python -W ignore $S/judge_fair.py test t2_dyn20 t2_hfit t2_hfit2 2>&1 | grep -v -i warn
.venv/bin/python -W ignore $S/craft_checks.py same 2>&1 | grep -v -i "warn\|pkg_res\|__import__\|^levels" | cut -c1-110
for c in c_gen c_dmg c_all; do echo "$c on the kept charts: $(.venv/bin/python -W ignore src/critic.py pipeline $c runs/eval_hfit2 2>&1 | tr -d '\n' | cut -c1-330)"; done
echo "finished $(date +%H:%M)"
