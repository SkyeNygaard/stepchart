#!/bin/bash
# 2026-11-16 evening: the rhythm network learns from two new things (NOTEBOOK, "Plan, rules written before running", 5:20 pm),
# with the stamina packs now in the training songs. (1) beats for the 389 new songs (large tracker, as the rest of the
# training data). (2) identity: today's code after patch_loud, 8 test songs, seed 0, against grows0 - STOP if not equal.
# (3) the rhythm network's inputs rebuilt (timing model v3e) with the mix's level as a fourth input and, for the training
# songs with separated parts, every chart again with the drums turned down. (4) three networks on b5's recipe: b10c control
# (level hidden, no drums-down charts), b10a (level), b10ad (level + drums-down). (5) each through the whole pipeline on the 54
# test songs, seeds 0-2. (6) reports. (7) three full songs (Wesley's Theory, King Kunta, Alright) with b5 and the three.
cd ~/Programming/ddr-chart-gen
R=research/scratch
echo "starts $(date +%H:%M)"
.venv/bin/python -W ignore src/beats.py mps > runs/beats_stamina.log 2>&1 || { echo "beats FAILED: $(tail -2 runs/beats_stamina.log)"; exit 1; }
echo "beats: $(head -1 runs/beats_stamina.log), failures $(grep -c FAILED runs/beats_stamina.log) ($(date +%H:%M))"
keep=runs/endtoend_test_keep20.json; cp runs/endtoend_test.json $keep
W() { .venv/bin/python -W ignore $R/e2e_with.py "$@"; }
W src/endtoend.py 8 test keep=true > runs/e2e_t2_ident3.log 2>&1 || { echo "identity run FAILED: $(tail -1 runs/e2e_t2_ident3.log | cut -c1-200)"; cp $keep runs/endtoend_test.json; exit 1; }
same=0; diff=0; for d in songs_eval/*/; do n=$(basename "$d"); [ -f "runs/eval_grows0_test/$n/$n.sm" ] || continue; if cmp -s "$d$n.sm" "runs/eval_grows0_test/$n/$n.sm"; then same=$((same+1)); else diff=$((diff+1)); echo "differs: $n"; fi; done
cp $keep runs/endtoend_test.json; rm -rf songs_eval; echo "identity after the patch: $same identical, $diff different ($(date +%H:%M))"
if [ $diff -ne 0 ] || [ $same -lt 5 ]; then echo "STOPPED"; exit 1; fi
.venv/bin/python -W ignore -c "import sys; sys.path.insert(0, 'src'); import bars; bars.DATA = 'data/bars48x'; bars.prep('mps', splits=('val', 'train'), loud=True, dd_splits=('train',))" > runs/bars48x_prep.log 2>&1 || { echo "prep FAILED: $(tail -3 runs/bars48x_prep.log)"; exit 1; }
grep wrote runs/bars48x_prep.log | tr '\n' ' '; echo "($(date +%H:%M))"
.venv/bin/python -W ignore src/halfbar.py prep data/bars48x data/bars24hx > runs/bars24hx_prep.log 2>&1 || { echo "half-bar prep FAILED: $(tail -3 runs/bars24hx_prep.log)"; exit 1; }
for m in "b10c no-dd c3" "b10a no-dd" "b10ad"; do set -- $m; name=$1; shift
  .venv/bin/python -W ignore src/halfbar.py train 6000 $name data/bars24hx "$@" > runs/${name}_train.log 2>&1 || { echo "$name training FAILED: $(tail -3 runs/${name}_train.log)"; exit 1; }
  echo "$name trained ($(date +%H:%M)): $(grep -m1 'training charts' runs/${name}_train.log | cut -c1-90) | best: $(grep '^step' runs/${name}_train.log | sort -k10,10 -n | head -1 | cut -c1-100)"
done
one() { tag=$1; shift; W src/endtoend.py 62 test keep=true "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-160)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; echo "$tag done $(date +%H:%M)"; }
for m in b10c b10a b10ad; do for k in 0 1 2; do one ${m}s$k bars=$m seed=$k; done; done
cp $keep runs/endtoend_test.json
.venv/bin/python -W ignore $R/judge_fair.py test t2_grows0 t2_grows1 t2_grows2 t2_b10cs0 t2_b10cs1 t2_b10cs2 t2_b10as0 t2_b10as1 t2_b10as2 t2_b10ads0 t2_b10ads1 t2_b10ads2 2>&1 | grep -v -i "warn\|pkg_res"
.venv/bin/python -W ignore $R/counts.py "b5 now=grows0,grows1,grows2" "b10c control=b10cs0,b10cs1,b10cs2" "b10a level=b10as0,b10as1,b10as2" "b10ad level+dd=b10ads0,b10ads1,b10ads2" 2>&1 | grep -v pkg_resources
.venv/bin/python -W ignore $R/rest_measures.py "b5=grows0,grows1,grows2" "b10c=b10cs0,b10cs1,b10cs2" "b10a=b10as0,b10as1,b10as2" "b10ad=b10ads0,b10ads1,b10ads2" 2>&1 | grep -v Warn
.venv/bin/python -W ignore $R/rest_ends.py grows0 b10cs0 b10as0 b10ads0 2>&1 | grep -v Warn
for m in b10c b10a b10ad; do .venv/bin/python -W ignore $R/level_spread.py ${m}s0 ${m}s1 ${m}s2 2>&1 | grep -A3 "estimator vs"; done
for f in b10cs0 b10cs1 b10cs2 b10as0 b10as1 b10as2 b10ads0 b10ads1 b10ads2; do echo "$f, whole-chart critic: $(.venv/bin/python -W ignore $R/pipe_critic.py keyed c_pipe2 test:runs/eval_${f}_test 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
K="Music/Kendrick Lamar -To Pimp a Butterfly (2015) [WEB]"
for m in b5 b10c b10a b10ad; do .venv/bin/python -W ignore $R/full_song_check.py $m "$K/01. Wesley_s Theory.mp3" "Wesley's Theory" "$K/03. King Kunta.mp3" "King Kunta" "$K/07. Alright.mp3" "Alright" 2>&1 | grep -v Warn; done
echo "finished $(date +%H:%M)"
