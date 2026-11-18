#!/bin/bash
# 2026-11-17 (NOTEBOOK "Plan: confirm six removals on three seeds, and settle the filter"): from the cleaned checkout,
# the audit's base settings (cln) and the same with six rules off together (six), seeds 0-2, same 62 test songs and
# measures as queue68; then the 17 full songs with the sound-start filter on and off. Waits for queue69.
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
R=research/scratch; PY=".venv/bin/python -W ignore"; S=()
for s in "Alright" "King Kunta" "LOVE. (FEAT. ZACARI.)" "i" "A Tale of 2 Citiez" "G.O.M.D." "No Role Modelz" "Killers" "Change" "These Walls" "Numb (Linkin Park Cover)" "Neighbors" "HUMBLE." "This Year" "Neon Laser Horizon" "Sin Dancing"; do S+=("songs/$s/$s.ogg"); done
WES="Music/Kendrick Lamar -To Pimp a Butterfly (2015) [WEB]/01. Wesley_s Theory.mp3"
while pgrep -f "queue69.sh" > /dev/null; do sleep 10; done
echo "starts $(date +%H:%M)"
F=$($PY -c "import json; print(json.dumps(json.load(open('runs/feel.json'))['w']).replace(' ', ''))"); M="bars_dial=feel feel_from=2 feel=$F dynamics=1.0"
keep=runs/endtoend_test_keep70.json; cp runs/endtoend_test.json $keep; TAGS=()
run() { tag=$1; shift; $PY src/endtoend.py 62 test keep=true bars=b11s $M "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-160)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; TAGS+=($tag); echo "$tag done $(date +%H:%M)"; }
run cln0 seed=0 || { cp $keep runs/endtoend_test.json; exit 1; }
for n in 1 2; do run cln$n seed=$n; done
for n in 0 1 2; do run six$n seed=$n vocal_led=false "inst_bias=[0,0,0,0,0]" jump_bias=0 down_jump=0 bars_guide=1.0 bars_own=0; done
cp $keep runs/endtoend_test.json
ALL="b11sh10f0 b11sh10f1 b11sh10f2 ${TAGS[*]}"
$PY $R/judge_fair.py test $(for t in $ALL; do echo -n "t2_$t "; done) 2>&1 | grep -v -i "warn\|pkg_res"
$PY $R/rest_measures.py $(for t in $ALL; do echo -n "$t=$t "; done) 2>&1 | grep -v Warn
$PY $R/rest_list.py $ALL 2>&1 | grep -v -i "warn\|pkg_res" | grep "charts;"
$PY $R/counts.py $(for t in $ALL; do echo -n "$t=$t "; done) 2>&1 | grep -v pkg_resources | cut -c1-900
for t in ${TAGS[*]}; do echo "$t, whole-chart critic: $($PY $R/pipe_critic.py keyed c_pipe2 test:runs/eval_${t}_test 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
$PY - $ALL <<'EOF'
import json, sys, numpy as np
for t in sys.argv[1:]:                                           # jumps and freezes per 100 steps, human -> ours, by difficulty group
    r = json.load(open(f"runs/endtoend_test_t2_{t}.json"))["charts"]
    g = lambda sel, who, k: 100 * np.mean([x[who][k] for x in r if sel(x["slot"])])
    print(f"{t:10s} jumps, up to Medium {g(lambda s: s < 3, 'human', 'jumps'):.2f} -> {g(lambda s: s < 3, 'gen', 'jumps'):.2f} | Hard up {g(lambda s: s >= 3, 'human', 'jumps'):.2f} -> {g(lambda s: s >= 3, 'gen', 'jumps'):.2f}"
          f" || freezes, up to Medium {g(lambda s: s < 3, 'human', 'holds'):.2f} -> {g(lambda s: s < 3, 'gen', 'holds'):.2f} | Hard up {g(lambda s: s >= 3, 'human', 'holds'):.2f} -> {g(lambda s: s >= 3, 'gen', 'holds'):.2f}")
EOF
echo "cuts done $(date +%H:%M)"
for o in "honest=true" "honest=false"; do out="runs/fill_survey_q70_$(echo $o | tr -c 'a-z0-9_\n' '_').log"; $PY $R/fill_survey.py mps b11s dynamics=1.0 "$o" -- "$WES" "${S[@]}" > $out 2>&1; echo "17 songs, $o: $(tail -2 $out | cut -c1-330)"; done
echo "finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
