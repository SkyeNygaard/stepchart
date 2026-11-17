#!/bin/bash
# 2026-11-16 8:30 pm (NOTEBOOK "Plan, written before running (queue59b)"): (1) label_check on 16 of Skye's full songs with b5: as now,
# push off, dial + push off. (2) b11s trained (b5's recipe on data/bars24hx, pointed by sound). (3) label_check: b10c and b11s, as now
# and with dial + push off. (4) 54 test cuts, seeds 0-2: b10c with dial + push off; b11s as now; b11s with dial + push off. (5) reports.
cd ~/Programming/ddr-chart-gen
R=research/scratch; S=()
for s in "Alright" "King Kunta" "LOVE. (FEAT. ZACARI.)" "i" "A Tale of 2 Citiez" "G.O.M.D." "No Role Modelz" "Killers" "Change" "These Walls" "Numb (Linkin Park Cover)" "Neighbors" "HUMBLE." "This Year" "Neon Laser Horizon" "Sin Dancing"; do S+=("songs/$s/$s.ogg"); done
L() { tag=$1; shift; .venv/bin/python -W ignore $R/label_check.py mps "$@" -- "${S[@]}" > runs/label_check_$tag.log 2>&1 || echo "label_check $tag FAILED: $(tail -2 runs/label_check_$tag.log | cut -c1-200)"; echo "label_check $tag done $(date +%H:%M)"; }
echo "starts $(date +%H:%M)"
L b5_now b5; L b5_nopush b5 dynamics=0; L b5_both b5 bars_dial=none dynamics=0
.venv/bin/python -W ignore $R/train_aim.py b11s none sound c3 no-dd 6000 > runs/b11s_train.log 2>&1 || { echo "b11s training FAILED: $(tail -3 runs/b11s_train.log)"; exit 1; }
echo "b11s trained ($(date +%H:%M)): best: $(grep '^step' runs/b11s_train.log | sort -k10,10 -n | head -1 | cut -c1-100)"
L b10c_now b10c; L b10c_both b10c bars_dial=none dynamics=0; L b11s_now b11s; L b11s_both b11s bars_dial=none dynamics=0
keep=runs/endtoend_test_keep22.json; cp runs/endtoend_test.json $keep
one() { tag=$1; shift; .venv/bin/python -W ignore $R/e2e_with.py src/endtoend.py 62 test keep=true "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-160)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; echo "$tag done $(date +%H:%M)"; }
for k in 0 1 2; do one b10cbs$k bars=b10c bars_dial=none dynamics=0 seed=$k; one b11ss$k bars=b11s seed=$k; one b11sbs$k bars=b11s bars_dial=none dynamics=0 seed=$k; done
cp $keep runs/endtoend_test.json
.venv/bin/python -W ignore $R/judge_fair.py test t2_b10cs0 t2_b10cs1 t2_b10cs2 t2_b10cbs0 t2_b10cbs1 t2_b10cbs2 t2_b11ss0 t2_b11ss1 t2_b11ss2 t2_b11sbs0 t2_b11sbs1 t2_b11sbs2 2>&1 | grep -v -i "warn\|pkg_res"
.venv/bin/python -W ignore $R/counts.py "b10c=b10cs0,b10cs1,b10cs2" "b10c both off=b10cbs0,b10cbs1,b10cbs2" "b11s=b11ss0,b11ss1,b11ss2" "b11s both off=b11sbs0,b11sbs1,b11sbs2" 2>&1 | grep -v pkg_resources
for g in "b10cs0 b10cs1 b10cs2" "b10cbs0 b10cbs1 b10cbs2" "b11ss0 b11ss1 b11ss2" "b11sbs0 b11sbs1 b11sbs2"; do .venv/bin/python -W ignore $R/play_measures.py $g 2>&1 | grep -v Warn | grep -A5 "^tags\|TWINS\|MISSED" | grep -v "^--\|FREEZES\|^$"; done
.venv/bin/python -W ignore $R/rest_measures.py "b10c=b10cs0,b10cs1,b10cs2" "b10c both off=b10cbs0,b10cbs1,b10cbs2" "b11s=b11ss0,b11ss1,b11ss2" "b11s both off=b11sbs0,b11sbs1,b11sbs2" 2>&1 | grep -v Warn
for f in b10cbs0 b10cbs1 b10cbs2 b11ss0 b11ss1 b11ss2 b11sbs0 b11sbs1 b11sbs2; do echo "$f, whole-chart critic: $(.venv/bin/python -W ignore $R/pipe_critic.py keyed c_pipe2 test:runs/eval_${f}_test 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
echo "finished $(date +%H:%M)"
