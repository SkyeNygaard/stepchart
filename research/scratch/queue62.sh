#!/bin/bash
# 2026-11-17 night (NOTEBOOK "queue62"): retrain on the wider music. Timing network v3f (ft_wide.py, from v3e), measured
# alone (arcade test with and without drums, held-out songs by kind, real drum-free stretches); the rhythm network's
# inputs rebuilt with it over old and new songs and b12s trained on them; then B (v3f + b11s) and C (v3f + b12s) against
# A (v3e + b11s, have: b11sh10s0-2), all with the mixed rule at push 1.0: 54 test cuts x 3 seeds, 16 full songs, four rap
# songs for rests. One GPU job at a time. runs/meta.json is not touched.
#   caffeinate -i bash research/scratch/queue62.sh <rap weight in the plain half>
cd ~/Programming/ddr-chart-gen
R=research/scratch; RAP=${1:-3}; PY=".venv/bin/python -W ignore"; S=()
for s in "Alright" "King Kunta" "LOVE. (FEAT. ZACARI.)" "i" "A Tale of 2 Citiez" "G.O.M.D." "No Role Modelz" "Killers" "Change" "These Walls" "Numb (Linkin Park Cover)" "Neighbors" "HUMBLE." "This Year" "Neon Laser Horizon" "Sin Dancing"; do S+=("songs/$s/$s.ogg"); done
WES="Music/Kendrick Lamar -To Pimp a Butterfly (2015) [WEB]/01. Wesley_s Theory.mp3"
for f in "${S[@]}" "$WES" runs/v3e/best.pt runs/b11s/best.pt runs/feel.json runs/endtoend_test_t2_b11sh10s0.json; do [ -f "$f" ] || { echo "missing $f"; exit 1; }; done
echo "starts $(date +%H:%M), rap weight $RAP"
keep=runs/endtoend_test_keep25.json; cp runs/endtoend_test.json $keep
W() { $PY $R/e2e_with.py "$@"; }
ident() { rm -rf songs_eval; W src/endtoend.py 8 test keep=true > runs/e2e_t2_ident7$1.log 2>&1 || { echo "identity run FAILED: $(tail -1 runs/e2e_t2_ident7$1.log | cut -c1-200)"; cp $keep runs/endtoend_test.json; return 1; }
  same=0; diff=0; for d in songs_eval/*/; do n=$(basename "$d"); if cmp -s "$d$n.sm" "runs/eval_ident_before_feel/$n/$n.sm"; then same=$((same+1)); else diff=$((diff+1)); echo "differs: $n"; fi; done
  cp $keep runs/endtoend_test.json; rm -rf songs_eval; echo "identity ($2): $same identical, $diff different ($(date +%H:%M))"; [ $diff -eq 0 ] && [ $same -ge 5 ]; }
ident a "after the copies rule in the index" || { echo "STOPPED"; exit 1; }

# 1. the timing network
$PY $R/ft_wide.py v3f 12000 $RAP > runs/ft_wide_v3f.log 2>&1 || { echo "ft_wide FAILED: $(tail -2 runs/ft_wide_v3f.log | cut -c1-300)"; exit 1; }
grep "plain half\|v3e on the validation\|separated songs to learn" runs/ft_wide_v3f.log; grep "== step" runs/ft_wide_v3f.log | cut -c1-90; echo "v3f trained $(date +%H:%M)"
# 2. alone: arcade test songs with and without drums; held-out songs by kind; real drum-free stretches
for m in v3e v3f; do $PY $R/drumless.py bench $m test > runs/drumless_w_$m.log 2>&1; grep -h -A4 "^model" runs/drumless_w_$m.log | cut -c1-260; done
$PY $R/kind_bench.py v3f > runs/kind_bench_v3f.log 2>&1; grep -A7 "^model" runs/kind_bench_v3f.log
$PY $R/quiet_drums.py v3e v3f > runs/quiet_drums_v3f.log 2>&1; grep -A7 "^HELD-OUT" runs/quiet_drums_v3f.log | cut -c1-420
echo "alone done $(date +%H:%M)"
# 3. the rhythm network on old and new songs, inputs from v3f
mkdir -p data/bars24hy; [ -f data/bars24hy/sound_twins.pkl ] || cp data/bars24hx/sound_twins.pkl data/bars24hy/
$PY $R/prep_wide.py v3f data/bars48y data/bars24hy > runs/prep_wide_v3f.log 2>&1 || { echo "prep FAILED: $(tail -2 runs/prep_wide_v3f.log | cut -c1-300)"; exit 1; }
grep "^wrote" runs/prep_wide_v3f.log; tail -1 runs/prep_wide_v3f.log | cut -c1-200; echo "prep done $(date +%H:%M)"
DATA=data/bars24hy $PY $R/train_aim.py b12s none sound c3 no-dd 6000 > runs/train_b12s.log 2>&1 || { echo "b12s FAILED: $(tail -2 runs/train_b12s.log | cut -c1-300)"; exit 1; }
grep "pointed by sound\|stock written" runs/train_b12s.log; grep -i "val" runs/train_b12s.log | tail -2 | cut -c1-200; echo "b12s trained $(date +%H:%M)"
# 4. whole pipeline on the test cuts
F=$($PY -c "import json; print(json.dumps(json.load(open('runs/feel.json'))['w']).replace(' ', ''))")
one() { tag=$1; shift; W src/endtoend.py 62 test keep=true "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-160)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; echo "$tag done $(date +%H:%M)"; }
for k in 0 1 2; do one v3fb11s$k placer=v3f bars=b11s bars_dial=feel feel_from=2 "feel=$F" dynamics=1.0 seed=$k; one v3fb12s$k placer=v3f bars=b12s bars_dial=feel feel_from=2 "feel=$F" dynamics=1.0 seed=$k; done
cp $keep runs/endtoend_test.json
$PY $R/judge_fair.py test t2_b11sh10s0 t2_b11sh10s1 t2_b11sh10s2 t2_v3fb11s0 t2_v3fb11s1 t2_v3fb11s2 t2_v3fb12s0 t2_v3fb12s1 t2_v3fb12s2 2>&1 | grep -v -i "warn\|pkg_res"
$PY $R/counts.py "A v3e+b11s=b11sh10s0,b11sh10s1,b11sh10s2" "B v3f+b11s=v3fb11s0,v3fb11s1,v3fb11s2" "C v3f+b12s=v3fb12s0,v3fb12s1,v3fb12s2" 2>&1 | grep -v pkg_resources
for g in "v3fb11s0 v3fb11s1 v3fb11s2" "v3fb12s0 v3fb12s1 v3fb12s2"; do $PY $R/play_measures.py $g 2>&1 | grep -v Warn | grep -A5 "^tags\|TWINS\|MISSED" | grep -v "^--\|FREEZES\|^$"; done
$PY $R/rest_measures.py "A v3e+b11s=b11sh10s0,b11sh10s1,b11sh10s2" "B v3f+b11s=v3fb11s0,v3fb11s1,v3fb11s2" "C v3f+b12s=v3fb12s0,v3fb12s1,v3fb12s2" 2>&1 | grep -v Warn
for f in v3fb11s0 v3fb11s1 v3fb11s2 v3fb12s0 v3fb12s1 v3fb12s2; do echo "$f, whole-chart critic: $($PY $R/pipe_critic.py keyed c_pipe2 test:runs/eval_${f}_test 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
echo "cuts done $(date +%H:%M)"
# 5. Skye's full songs
L() { tag=$1; shift; $PY $R/label_check.py mps "$@" -- "${S[@]}" > runs/label_check_$tag.log 2>&1 && echo "label_check $tag done $(date +%H:%M)" || echo "label_check $tag FAILED: $(tail -1 runs/label_check_$tag.log | cut -c1-200)"; }
L v3f_b11s b11s placer=v3f bars_dial=feel feel_from=2 label=feel feel_tol=0.75 "feel=$F" dynamics=1.0
L v3f_b12s b12s placer=v3f bars_dial=feel feel_from=2 label=feel feel_tol=0.75 "feel=$F" dynamics=1.0
for a in "$WES" "songs/King Kunta/King Kunta.ogg" "songs/Alright/Alright.ogg" "songs/HUMBLE./HUMBLE..ogg"; do echo "== $(basename "$a")"; $PY $R/span_check.py mps "$a" 180 210 b11s:dynamics=1.0 b11s:placer=v3f,dynamics=1.0 b12s:placer=v3f,dynamics=1.0 2>&1 | grep "steps in"; done
echo "finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
