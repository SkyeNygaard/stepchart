#!/bin/bash
# 2026-11-16 11:15 pm (NOTEBOOK "Plan, written before running (queue60)"): drafts chosen and charts numbered by what they
# feel like. (1) 8 test songs with today's code, kept as the reference. (2) patch_feel.py, fit_feel.py. (3) the same 8
# songs again - STOP unless every file is identical. (4) 16 full songs: b11s as now, and feel-chosen / feel-numbered with
# the push at 2.0, 1.0 and 0. (5) the 54 test cuts, seeds 0-2, feel-chosen with the push at 2.0, 1.0, 0. (6) reports.
cd ~/Programming/ddr-chart-gen
R=research/scratch; S=()
for s in "Alright" "King Kunta" "LOVE. (FEAT. ZACARI.)" "i" "A Tale of 2 Citiez" "G.O.M.D." "No Role Modelz" "Killers" "Change" "These Walls" "Numb (Linkin Park Cover)" "Neighbors" "HUMBLE." "This Year" "Neon Laser Horizon" "Sin Dancing"; do S+=("songs/$s/$s.ogg"); done
for f in "${S[@]}"; do [ -f "$f" ] || { echo "missing $f"; exit 1; }; done
echo "starts $(date +%H:%M)"
keep=runs/endtoend_test_keep24.json; cp runs/endtoend_test.json $keep
W() { .venv/bin/python -W ignore $R/e2e_with.py "$@"; }
rm -rf songs_eval runs/eval_ident_before_feel
W src/endtoend.py 8 test keep=true > runs/e2e_t2_ident5a.log 2>&1 || { echo "reference run FAILED: $(tail -1 runs/e2e_t2_ident5a.log | cut -c1-200)"; cp $keep runs/endtoend_test.json; exit 1; }
mv songs_eval runs/eval_ident_before_feel
.venv/bin/python $R/patch_feel.py || { echo "patch FAILED"; cp $keep runs/endtoend_test.json; exit 1; }
.venv/bin/python -W ignore src/generate.py > runs/generate_check.log 2>&1; tail -1 runs/generate_check.log | cut -c1-160
.venv/bin/python -W ignore $R/fit_feel.py 2>&1 | grep -v Warn || { echo "fit FAILED"; cp $keep runs/endtoend_test.json; exit 1; }
W src/endtoend.py 8 test keep=true > runs/e2e_t2_ident5b.log 2>&1 || { echo "identity run FAILED: $(tail -1 runs/e2e_t2_ident5b.log | cut -c1-200)"; cp $keep runs/endtoend_test.json; exit 1; }
same=0; diff=0; for d in songs_eval/*/; do n=$(basename "$d"); if cmp -s "$d$n.sm" "runs/eval_ident_before_feel/$n/$n.sm"; then same=$((same+1)); else diff=$((diff+1)); echo "differs: $n"; fi; done
cp $keep runs/endtoend_test.json; rm -rf songs_eval; echo "identity after the patch: $same identical, $diff different ($(date +%H:%M))"
if [ $diff -ne 0 ] || [ $same -lt 5 ]; then echo "STOPPED"; exit 1; fi
F=$(.venv/bin/python -c "import json; print(json.dumps(json.load(open('runs/feel.json'))['w']).replace(' ', ''))")
L() { tag=$1; shift; .venv/bin/python -W ignore $R/label_check.py mps "$@" -- "${S[@]}" > runs/label_check_$tag.log 2>&1 && echo "label_check $tag done $(date +%H:%M)" || echo "label_check $tag FAILED: $(tail -1 runs/label_check_$tag.log | cut -c1-200)"; }
L b11s_now2 b11s; L b11s_feel20 b11s bars_dial=feel label=feel "feel=$F"; L b11s_feel10 b11s bars_dial=feel label=feel "feel=$F" dynamics=1.0; L b11s_feel0 b11s bars_dial=feel label=feel "feel=$F" dynamics=0
one() { tag=$1; shift; W src/endtoend.py 62 test keep=true "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-160)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; echo "$tag done $(date +%H:%M)"; }
for k in 0 1 2; do one b11sf20s$k bars=b11s bars_dial=feel "feel=$F" seed=$k; one b11sf10s$k bars=b11s bars_dial=feel "feel=$F" dynamics=1.0 seed=$k; one b11sf0s$k bars=b11s bars_dial=feel "feel=$F" dynamics=0 seed=$k; done
cp $keep runs/endtoend_test.json
.venv/bin/python -W ignore $R/judge_fair.py test t2_b11ss0 t2_b11ss1 t2_b11ss2 t2_b11sf20s0 t2_b11sf20s1 t2_b11sf20s2 t2_b11sf10s0 t2_b11sf10s1 t2_b11sf10s2 t2_b11sf0s0 t2_b11sf0s1 t2_b11sf0s2 2>&1 | grep -v -i "warn\|pkg_res"
.venv/bin/python -W ignore $R/counts.py "b11s=b11ss0,b11ss1,b11ss2" "feel 2.0=b11sf20s0,b11sf20s1,b11sf20s2" "feel 1.0=b11sf10s0,b11sf10s1,b11sf10s2" "feel 0=b11sf0s0,b11sf0s1,b11sf0s2" 2>&1 | grep -v pkg_resources
for g in "b11sf20s0 b11sf20s1 b11sf20s2" "b11sf10s0 b11sf10s1 b11sf10s2" "b11sf0s0 b11sf0s1 b11sf0s2"; do .venv/bin/python -W ignore $R/play_measures.py $g 2>&1 | grep -v Warn | grep -A5 "^tags\|TWINS\|MISSED" | grep -v "^--\|FREEZES\|^$"; done
.venv/bin/python -W ignore $R/rest_measures.py "b11s=b11ss0,b11ss1,b11ss2" "feel 2.0=b11sf20s0,b11sf20s1,b11sf20s2" "feel 1.0=b11sf10s0,b11sf10s1,b11sf10s2" "feel 0=b11sf0s0,b11sf0s1,b11sf0s2" 2>&1 | grep -v Warn
for f in b11sf20s0 b11sf20s1 b11sf20s2 b11sf10s0 b11sf10s1 b11sf10s2 b11sf0s0 b11sf0s1 b11sf0s2; do echo "$f, whole-chart critic: $(.venv/bin/python -W ignore $R/pipe_critic.py keyed c_pipe2 test:runs/eval_${f}_test 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
echo "finished $(date +%H:%M)"
