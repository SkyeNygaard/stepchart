#!/bin/bash
# 2026-11-16 8:40 pm, after queue59b (NOTEBOOK "queue59c"): rhythm networks told what to aim for (the level's typical busiest 8 s):
# b11p, and b11sp (also pointed by sound). Push off, no dial. Full songs (label_check), then the 54 test cuts, seeds 0-2, reports.
cd ~/Programming/ddr-chart-gen
while pgrep -f "research/scratch/queue59b.sh" > /dev/null; do sleep 20; done
R=research/scratch; S=()
for s in "Alright" "King Kunta" "LOVE. (FEAT. ZACARI.)" "i" "A Tale of 2 Citiez" "G.O.M.D." "No Role Modelz" "Killers" "Change" "These Walls" "Numb (Linkin Park Cover)" "Neighbors" "HUMBLE." "This Year" "Neon Laser Horizon" "Sin Dancing"; do S+=("songs/$s/$s.ogg"); done
L() { tag=$1; shift; .venv/bin/python -W ignore $R/label_check.py mps "$@" -- "${S[@]}" > runs/label_check_$tag.log 2>&1 || echo "label_check $tag FAILED: $(tail -2 runs/label_check_$tag.log | cut -c1-200)"; echo "label_check $tag done $(date +%H:%M)"; }
echo "starts $(date +%H:%M)"
for m in "b11p peak" "b11sp peak sound"; do set -- $m; name=$1; shift
  .venv/bin/python -W ignore $R/train_aim.py $name "$@" c3 no-dd 6000 > runs/${name}_train.log 2>&1 || { echo "$name training FAILED: $(tail -3 runs/${name}_train.log)"; exit 1; }
  echo "$name trained ($(date +%H:%M)): best: $(grep '^step' runs/${name}_train.log | sort -k10,10 -n | head -1 | cut -c1-100)"
done
L b11p_nopush b11p dynamics=0; L b11sp_nopush b11sp dynamics=0
keep=runs/endtoend_test_keep23.json; cp runs/endtoend_test.json $keep
one() { tag=$1; shift; .venv/bin/python -W ignore $R/e2e_with.py src/endtoend.py 62 test keep=true "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-160)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; echo "$tag done $(date +%H:%M)"; }
for k in 0 1 2; do one b11pns$k bars=b11p dynamics=0 seed=$k; one b11spns$k bars=b11sp dynamics=0 seed=$k; done
cp $keep runs/endtoend_test.json
.venv/bin/python -W ignore $R/judge_fair.py test t2_b10cs0 t2_b10cs1 t2_b10cs2 t2_b11pns0 t2_b11pns1 t2_b11pns2 t2_b11spns0 t2_b11spns1 t2_b11spns2 2>&1 | grep -v -i "warn\|pkg_res"
.venv/bin/python -W ignore $R/counts.py "b10c=b10cs0,b10cs1,b10cs2" "b11p push off=b11pns0,b11pns1,b11pns2" "b11sp push off=b11spns0,b11spns1,b11spns2" 2>&1 | grep -v pkg_resources
for g in "b11pns0 b11pns1 b11pns2" "b11spns0 b11spns1 b11spns2"; do .venv/bin/python -W ignore $R/play_measures.py $g 2>&1 | grep -v Warn | grep -A5 "^tags\|TWINS\|MISSED" | grep -v "^--\|FREEZES\|^$"; done
.venv/bin/python -W ignore $R/rest_measures.py "b11p push off=b11pns0,b11pns1,b11pns2" "b11sp push off=b11spns0,b11spns1,b11spns2" 2>&1 | grep -v Warn
for f in b11pns0 b11pns1 b11pns2 b11spns0 b11spns1 b11spns2; do echo "$f, whole-chart critic: $(.venv/bin/python -W ignore $R/pipe_critic.py keyed c_pipe2 test:runs/eval_${f}_test 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
echo "finished $(date +%H:%M)"
