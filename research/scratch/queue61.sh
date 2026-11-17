#!/bin/bash
# 2026-11-16 midnight (NOTEBOOK "queue61"): drafts by count for Beginner and Easy, by feel from Medium up; numbered by feel;
# push 2.0 and 1.0. Identity first. 16 full songs, the 54 test cuts x 3 seeds, reports. Then the new packs go into the
# index (patch_variety.py, ingest.sh) with one more identity check after the index is rebuilt.
cd ~/Programming/ddr-chart-gen
R=research/scratch; S=()
for s in "Alright" "King Kunta" "LOVE. (FEAT. ZACARI.)" "i" "A Tale of 2 Citiez" "G.O.M.D." "No Role Modelz" "Killers" "Change" "These Walls" "Numb (Linkin Park Cover)" "Neighbors" "HUMBLE." "This Year" "Neon Laser Horizon" "Sin Dancing"; do S+=("songs/$s/$s.ogg"); done
for f in "${S[@]}"; do [ -f "$f" ] || { echo "missing $f"; exit 1; }; done
echo "starts $(date +%H:%M)"
keep=runs/endtoend_test_keep25.json; cp runs/endtoend_test.json $keep
W() { .venv/bin/python -W ignore $R/e2e_with.py "$@"; }
ident() { rm -rf songs_eval; W src/endtoend.py 8 test keep=true > runs/e2e_t2_ident6$1.log 2>&1 || { echo "identity run FAILED: $(tail -1 runs/e2e_t2_ident6$1.log | cut -c1-200)"; cp $keep runs/endtoend_test.json; return 1; }
  same=0; diff=0; for d in songs_eval/*/; do n=$(basename "$d"); if cmp -s "$d$n.sm" "runs/eval_ident_before_feel/$n/$n.sm"; then same=$((same+1)); else diff=$((diff+1)); echo "differs: $n"; fi; done
  cp $keep runs/endtoend_test.json; rm -rf songs_eval; echo "identity ($2): $same identical, $diff different ($(date +%H:%M))"; [ $diff -eq 0 ] && [ $same -ge 5 ]; }
ident a "after the feel_from edit" || { echo "STOPPED"; exit 1; }
F=$(.venv/bin/python -c "import json; print(json.dumps(json.load(open('runs/feel.json'))['w']).replace(' ', ''))")
L() { tag=$1; shift; .venv/bin/python -W ignore $R/label_check.py mps "$@" -- "${S[@]}" > runs/label_check_$tag.log 2>&1 && echo "label_check $tag done $(date +%H:%M)" || echo "label_check $tag FAILED: $(tail -1 runs/label_check_$tag.log | cut -c1-200)"; }
L b11s_hyb20 b11s bars_dial=feel feel_from=2 label=feel feel_tol=0.75 "feel=$F"; L b11s_hyb10 b11s bars_dial=feel feel_from=2 label=feel feel_tol=0.75 "feel=$F" dynamics=1.0
one() { tag=$1; shift; W src/endtoend.py 62 test keep=true "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-160)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; echo "$tag done $(date +%H:%M)"; }
for k in 0 1 2; do one b11sh20s$k bars=b11s bars_dial=feel feel_from=2 "feel=$F" seed=$k; one b11sh10s$k bars=b11s bars_dial=feel feel_from=2 "feel=$F" dynamics=1.0 seed=$k; done
cp $keep runs/endtoend_test.json
.venv/bin/python -W ignore $R/judge_fair.py test t2_b11ss0 t2_b11ss1 t2_b11ss2 t2_b11sh20s0 t2_b11sh20s1 t2_b11sh20s2 t2_b11sh10s0 t2_b11sh10s1 t2_b11sh10s2 2>&1 | grep -v -i "warn\|pkg_res"
.venv/bin/python -W ignore $R/counts.py "b11s=b11ss0,b11ss1,b11ss2" "hybrid 2.0=b11sh20s0,b11sh20s1,b11sh20s2" "hybrid 1.0=b11sh10s0,b11sh10s1,b11sh10s2" 2>&1 | grep -v pkg_resources
for g in "b11sh20s0 b11sh20s1 b11sh20s2" "b11sh10s0 b11sh10s1 b11sh10s2"; do .venv/bin/python -W ignore $R/play_measures.py $g 2>&1 | grep -v Warn | grep -A5 "^tags\|TWINS\|MISSED" | grep -v "^--\|FREEZES\|^$"; done
.venv/bin/python -W ignore $R/rest_measures.py "b11s=b11ss0,b11ss1,b11ss2" "hybrid 2.0=b11sh20s0,b11sh20s1,b11sh20s2" "hybrid 1.0=b11sh10s0,b11sh10s1,b11sh10s2" 2>&1 | grep -v Warn
for f in b11sh20s0 b11sh20s1 b11sh20s2 b11sh10s0 b11sh10s1 b11sh10s2; do echo "$f, whole-chart critic: $(.venv/bin/python -W ignore $R/pipe_critic.py keyed c_pipe2 test:runs/eval_${f}_test 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
echo "feel test finished $(date +%H:%M)"
# the new packs into the index
.venv/bin/python $R/fix_big_style.py | head -1
.venv/bin/python $R/patch_variety.py || { echo "patch_variety FAILED"; exit 1; }
bash $R/ingest.sh index || exit 1
ident b "after the index was rebuilt" || { echo "STOPPED: the rebuilt index changes test charts"; exit 1; }
bash $R/ingest.sh rest || exit 1
echo "finished $(date +%H:%M)"
