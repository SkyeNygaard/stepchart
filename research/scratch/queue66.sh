#!/bin/bash
# 2026-11-17 (NOTEBOOK "a filter that reaches half a 16th, then a rhythm network taught on planted off-grid stretches").
# Part 1: bars_reach (src/generate.py, patched before this starts): identity, the 17 songs, Wesley's quiet opening, the
# test cuts with the filter on. Part 2: b13p = b11s's recipe on inputs with planted off-grid stretches (prep_shift.py),
# then alone, on the 17 songs, on the 54 test cuts x 3 seeds and on the 63 held-out songs of the new kinds x 2 seeds.
# One GPU job at a time. runs/meta.json is not touched.   caffeinate -i bash research/scratch/queue66.sh
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"; S=()
for s in "Alright" "King Kunta" "LOVE. (FEAT. ZACARI.)" "i" "A Tale of 2 Citiez" "G.O.M.D." "No Role Modelz" "Killers" "Change" "These Walls" "Numb (Linkin Park Cover)" "Neighbors" "HUMBLE." "This Year" "Neon Laser Horizon" "Sin Dancing"; do S+=("songs/$s/$s.ogg"); done
WES="Music/Kendrick Lamar -To Pimp a Butterfly (2015) [WEB]/01. Wesley_s Theory.mp3"
grep -q bars_reach src/generate.py || { echo "src/generate.py has no bars_reach: STOPPED"; exit 1; }
echo "starts $(date +%H:%M)"
F=$($PY -c "import json; print(json.dumps(json.load(open('runs/feel.json'))['w']).replace(' ', ''))"); M="bars_dial=feel feel_from=2 feel=$F dynamics=1.0"
keep=runs/endtoend_test_keep25.json; cp runs/endtoend_test.json $keep
W() { $PY $R/e2e_with.py "$@"; }
ident() { rm -rf songs_eval; W src/endtoend.py 8 test keep=true > runs/e2e_t2_ident7$1.log 2>&1 || { echo "identity run FAILED: $(tail -1 runs/e2e_t2_ident7$1.log | cut -c1-200)"; cp $keep runs/endtoend_test.json; return 1; }
  same=0; diff=0; for d in songs_eval/*/; do n=$(basename "$d"); if cmp -s "$d$n.sm" "runs/eval_ident_before_feel/$n/$n.sm"; then same=$((same+1)); else diff=$((diff+1)); echo "differs: $n"; fi; done
  cp $keep runs/endtoend_test.json; rm -rf songs_eval; echo "identity ($2): $same identical, $diff different ($(date +%H:%M))"; [ $diff -eq 0 ] && [ $same -ge 5 ]; }
one() { tag=$1; shift; W filter src/endtoend.py 62 test keep=true "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-160)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; echo "$tag done $(date +%H:%M)"; }
survey() { out=runs/fill_survey_$1.log; shift; $PY $R/fill_survey.py mps "$@" -- "$WES" "${S[@]}" > $out 2>&1; tail -1 $out | cut -c1-400; }

# 1. the filter's reach
ident r "after bars_reach, test cuts (filter off)" || { echo "STOPPED"; exit 1; }
survey b11s_same b11s dynamics=1.0 honest=true > /dev/null
if cmp -s runs/fill_survey_b11s_same.log runs/fill_survey_b11s_honest_true.log; then echo "full songs with the filter on, bars_reach unset: identical to before the edit"; else echo "full songs with the filter on DIFFER from before the edit: STOPPED"; diff runs/fill_survey_b11s_same.log runs/fill_survey_b11s_honest_true.log | head -6 | cut -c1-200; exit 1; fi
for r in 0.5 0.35; do echo "reach $r: $(survey b11s_reach$r b11s dynamics=1.0 bars_reach=$r)"; done
for span in "0 20" "180 210"; do echo "== Wesley's Theory $span s"; $PY $R/span_check.py mps "$WES" $span b11s:dynamics=1.0 b11s:dynamics=1.0,bars_reach=0.5 2>&1 | grep "steps in" | cut -c1-330; done
for k in 0 1 2; do one b11sh10f$k bars=b11s $M seed=$k; one b11sh10fr$k bars=b11s $M seed=$k bars_reach=0.5; done
cp $keep runs/endtoend_test.json
A0="b11sh10f0,b11sh10f1,b11sh10f2"; A1="b11sh10fr0,b11sh10fr1,b11sh10fr2"
$PY $R/rest_list.py b11sh10s0 b11sh10s1 b11sh10s2 ${A0//,/ } ${A1//,/ } 2>&1 | grep -v -i "warn\|pkg_res" | grep "charts;"
$PY $R/judge_fair.py test t2_b11sh10s0 t2_b11sh10s1 t2_b11sh10s2 t2_${A0//,/ t2_} t2_${A1//,/ t2_} 2>&1 | grep -v -i "warn\|pkg_res"
$PY $R/counts.py "filter off=b11sh10s0,b11sh10s1,b11sh10s2" "A0 filter on=$A0" "A1 on, wide=$A1" 2>&1 | grep -v pkg_resources
$PY $R/rest_measures.py "filter off=b11sh10s0,b11sh10s1,b11sh10s2" "A0 filter on=$A0" "A1 on, wide=$A1" 2>&1 | grep -v Warn
for g in "${A0//,/ }" "${A1//,/ }"; do $PY $R/play_measures.py $g 2>&1 | grep -v Warn | grep -A5 "^tags\|TWINS" | grep -v "^--\|FREEZES\|MISSED\|^$"; done
for f in ${A0//,/ } ${A1//,/ }; do echo "$f, whole-chart critic: $($PY $R/pipe_critic.py keyed c_pipe2 test:runs/eval_${f}_test 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
echo "part 1 done $(date +%H:%M)"

# 2. the rhythm network taught on planted off-grid stretches
$PY $R/prep_shift.py v3e data/bars48x data/bars48z data/bars24hz 0.5 > runs/prep_shift_z.log 2>&1 || { echo "prep FAILED: $(tail -2 runs/prep_shift_z.log | cut -c1-300)"; exit 1; }
grep "^wrote\|planted stretch" runs/prep_shift_z.log | cut -c1-200; echo "inputs done $(date +%H:%M)"
cp data/bars24hx/sound_twins.pkl data/bars24hz/
DATA=data/bars24hz $PY $R/train_aim.py b13p none sound c3 no-dd 6000 > runs/b13p_train.log 2>&1 || { echo "b13p FAILED: $(tail -2 runs/b13p_train.log | cut -c1-300)"; exit 1; }
grep "pointed by sound" runs/b13p_train.log | cut -c1-120; grep "exact rhythm" runs/b13p_train.log | tail -1 | cut -c1-200; echo "(b11s: $(grep 'exact rhythm' runs/b11s_train.log | tail -1 | cut -c24-90))"; echo "b13p trained $(date +%H:%M)"
echo "== Wesley's Theory 180-210 s, level 12, b13p, filter off"; $PY $R/trace_span.py mps "$WES" 180 210 b13p dynamics=1.0 "only=[12]" honest=false 2>&1 | grep "inside:" | cut -c1-330
echo "b13p, filter off: $(survey b13p_honest_false b13p dynamics=1.0 honest=false)"
echo "b13p, filter on, reach 0.5: $(survey b13p_reach0.5 b13p dynamics=1.0 bars_reach=0.5)"
for k in 0 1 2; do one b13pfr$k bars=b13p $M seed=$k bars_reach=0.5; done; P1="b13pfr0,b13pfr1,b13pfr2"
cp $keep runs/endtoend_test.json
$PY $R/judge_fair.py test t2_${A0//,/ t2_} t2_${A1//,/ t2_} t2_${P1//,/ t2_} 2>&1 | grep -v -i "warn\|pkg_res"
$PY $R/counts.py "A0 filter on=$A0" "A1 on, wide=$A1" "P1 b13p, on, wide=$P1" 2>&1 | grep -v pkg_resources
$PY $R/play_measures.py ${P1//,/ } 2>&1 | grep -v Warn | grep -A5 "^tags\|TWINS\|MISSED" | grep -v "^--\|FREEZES\|^$"
$PY $R/rest_measures.py "A0 filter on=$A0" "A1 on, wide=$A1" "P1 b13p, on, wide=$P1" 2>&1 | grep -v Warn
$PY $R/rest_list.py ${P1//,/ } 2>&1 | grep -v -i "warn\|pkg_res" | grep "charts;"
for f in ${P1//,/ }; do echo "$f, whole-chart critic: $($PY $R/pipe_critic.py keyed c_pipe2 test:runs/eval_${f}_test 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
echo "cuts done $(date +%H:%M)"
K() { tag=$1; shift; $PY $R/kind_e2e.py run $tag "$@" > runs/kind_e2e_$tag.log 2>&1 && echo "$tag done $(date +%H:%M)" || echo "$tag FAILED: $(tail -1 runs/kind_e2e_$tag.log | cut -c1-200)"; }
for k in 0 1; do K af$k bars=b11s $M seed=$k filter=true; K afr$k bars=b11s $M seed=$k filter=true bars_reach=0.5; K pfr$k bars=b13p $M seed=$k filter=true bars_reach=0.5; done
$PY $R/kind_e2e.py table "filter off=a0,a1" "A0 filter on=af0,af1" "A1 on, wide=afr0,afr1" "P1 b13p, on, wide=pfr0,pfr1" 2>&1 | grep -v -i "warn\|pkg_res" | grep "ALL NEW\|^[AP]\|^filter\|overlap"
echo "finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
