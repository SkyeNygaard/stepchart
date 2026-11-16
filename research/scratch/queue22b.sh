#!/bin/bash
# The re-weighted freeze lengths (plain draw; x2 for "ends on the next step", x0.45 for "runs past it") in the whole pipeline, charts kept.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
cp runs/endtoend_test.json $S/endtoend_test_dyn20.json
.venv/bin/python src/endtoend.py 62 test keep=true hold_temp=1.0 "hold_fit=[2,0.45]" > runs/e2e_t2_hfit.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_hfit.json
mkdir -p runs/eval_hfit; for d in songs_eval/*/; do n=$(basename "$d"); mkdir -p "runs/eval_hfit/$n" && cp "$d"/*.sm "$d"/info.json "runs/eval_hfit/$n/" 2>/dev/null; done
cp $S/endtoend_test_dyn20.json runs/endtoend_test.json; echo "run done $(date +%H:%M)"
.venv/bin/python -W ignore $S/judge_fair.py test t2_dyn20 t2_hfit 2>&1 | grep -v -i warn
.venv/bin/python -W ignore $S/craft_checks.py same 2>&1 | grep -v -i "warn\|pkg_res\|__import__\|^levels" | cut -c1-110
for c in c_gen c_dmg c_all; do echo "$c on the kept charts: $(.venv/bin/python -W ignore src/critic.py pipeline $c runs/eval_hfit 2>&1 | tr -d '\n' | cut -c1-330)"; done
awk '/Hard-Challenge \(72/{f=1} f' runs/e2e_t2_hfit.log | grep -E "holds, % of steps|last step|crossed|squeezed" | cut -c1-100
echo "finished $(date +%H:%M)"
