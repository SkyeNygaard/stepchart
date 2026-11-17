#!/bin/bash
# 2026-11-17 (NOTEBOOK "what blocks the steps in an off-grid stretch"): the "only where a sound starts" filter, on and off:
# Wesley's Theory 3:00-3:30 traced, the 17 full songs surveyed, pipeline A on the test cuts with the filter ON as shipped.
# Waits for queue64 (one GPU job at a time). runs/meta.json and src/ are not touched.
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"; S=()
for s in "Alright" "King Kunta" "LOVE. (FEAT. ZACARI.)" "i" "A Tale of 2 Citiez" "G.O.M.D." "No Role Modelz" "Killers" "Change" "These Walls" "Numb (Linkin Park Cover)" "Neighbors" "HUMBLE." "This Year" "Neon Laser Horizon" "Sin Dancing"; do S+=("songs/$s/$s.ogg"); done
WES="Music/Kendrick Lamar -To Pimp a Butterfly (2015) [WEB]/01. Wesley_s Theory.mp3"
while pgrep -f "queue64.sh" > /dev/null; do sleep 10; done
echo "starts $(date +%H:%M)"
for h in true false; do echo "== Wesley's Theory 180-210 s, level 12, filter on=$h"; $PY $R/trace_span.py mps "$WES" 180 210 b11s dynamics=1.0 "only=[12]" honest=$h 2>&1 | grep -v -i "warn\|pkg_res" | cut -c1-400; done
for h in true false; do $PY $R/fill_survey.py mps b11s dynamics=1.0 honest=$h -- "$WES" "${S[@]}" > runs/fill_survey_b11s_honest_$h.log 2>&1; echo "filter on=$h: $(tail -1 runs/fill_survey_b11s_honest_$h.log | cut -c1-400)"; done
echo "survey done $(date +%H:%M)"
F=$($PY -c "import json; print(json.dumps(json.load(open('runs/feel.json'))['w']).replace(' ', ''))")
keep=runs/endtoend_test_keep25.json; cp runs/endtoend_test.json $keep; tag=b11sh10hon0
$PY $R/e2e_with.py src/endtoend.py 62 test keep=true bars=b11s bars_dial=feel feel_from=2 "feel=$F" dynamics=1.0 seed=0 honest=true > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json && { rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; echo "$tag done $(date +%H:%M)"; } || echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-200)"
cp $keep runs/endtoend_test.json
$PY $R/rest_list.py b11sh10s0 $tag 2>&1 | grep -v -i "warn\|pkg_res" | grep "charts;"
$PY $R/counts.py "filter off=b11sh10s0" "filter on=$tag" 2>&1 | grep -v pkg_resources | head -4 | cut -c1-200
$PY $R/rest_measures.py "filter off=b11sh10s0" "filter on=$tag" 2>&1 | grep -v Warn
echo "finished $(date +%H:%M)"
