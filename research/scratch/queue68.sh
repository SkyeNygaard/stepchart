#!/bin/bash
# 2026-11-17 (NOTEBOOK "the rule audit"; HAND_WRITTEN_RULES.md section 9a): the configuration that would ship (v3e + b11s,
# mixed rule, push 1.0, sound-start filter on, levels as asked) with each live hand-written rule switched off in turn -
# same 54 test cuts, same seed, same measures. Waits for queue66 and queue67. runs/meta.json and src/ are not touched.
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"; S=()
for s in "Alright" "King Kunta" "LOVE. (FEAT. ZACARI.)" "i" "A Tale of 2 Citiez" "G.O.M.D." "No Role Modelz" "Killers" "Change" "These Walls" "Numb (Linkin Park Cover)" "Neighbors" "HUMBLE." "This Year" "Neon Laser Horizon" "Sin Dancing"; do S+=("songs/$s/$s.ogg"); done
WES="Music/Kendrick Lamar -To Pimp a Butterfly (2015) [WEB]/01. Wesley_s Theory.mp3"
while pgrep -f "queue66.sh|queue67.sh" > /dev/null; do sleep 10; done
[ -f runs/endtoend_test_t2_b11sh10f0.json ] || { echo "no base run (b11sh10f0): STOPPED"; exit 1; }
echo "starts $(date +%H:%M)"
F=$($PY -c "import json; print(json.dumps(json.load(open('runs/feel.json'))['w']).replace(' ', ''))"); M="bars_dial=feel feel_from=2 feel=$F dynamics=1.0"
keep=runs/endtoend_test_keep25.json; cp runs/endtoend_test.json $keep; TAGS=()
run() { flag=$1; tag=$2; shift 2; $PY $R/e2e_with.py $flag src/endtoend.py 62 test keep=true bars=b11s $M seed=0 "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-160)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; TAGS+=($tag); echo "$tag done $(date +%H:%M)"; }
run filter au_dyn0 dynamics=0                       # 24 the loudness push
run filter au_guide1 bars_guide=1.0                 # 28 style strength
run filter au_own0 bars_own=0                       # 29 rhythms allowed per difficulty
run filter au_stam0 stamina=null                    # 32 stamina budget
run filter au_asks0 "bars_asks=[0]"                 # 37 the density dial (one draft)
run filter au_voc0 vocal_led=false                  # 25 vocal-led stretches
run filter au_inst0 "inst_bias=[0,0,0,0,0]"         # 53 instrument pushes on arrows
run filter au_jump0 jump_bias=0                     # 46 nudge towards jumps
run filter au_mir0 echo_mirror=0                    # 48 mirror a repeated bar
run filter au_shape0 "echo_shape=[0,0]"             # 50 repeat a bar's jump-and-freeze shape
run filter au_down0 down_jump=0                     # 52 jump on a bar's first beat
run filter au_sty0 arrow_style_q=null               # 45 each chart its own share of jumps and freezes (off: the average for all)
run filter au_hold0 hold_model=null                 # 58 freeze lengths from their own network (off: the arrow network's)
run filter au_arrows0 jump_bias=0 echo_mirror=0 "echo_shape=[0,0]" down_jump=0 "inst_bias=[0,0,0,0,0]"      # every arrow dial at once
run "" au_rhythm0 dynamics=0 bars_guide=1.0 bars_own=0 stamina=null vocal_led=false                        # every rhythm rule at once, the filter too
cp $keep runs/endtoend_test.json
ALL="b11sh10f0 b11sh10f1 b11sh10f2 b11sh10s0 ${TAGS[*]}"
$PY $R/judge_fair.py test $(for t in $ALL; do echo -n "t2_$t "; done) 2>&1 | grep -v -i "warn\|pkg_res"
$PY $R/rest_measures.py $(for t in $ALL; do echo -n "$t=$t "; done) 2>&1 | grep -v Warn
$PY $R/rest_list.py $ALL 2>&1 | grep -v -i "warn\|pkg_res" | grep "charts;"
$PY $R/counts.py $(for t in $ALL; do echo -n "$t=$t "; done) 2>&1 | grep -v pkg_resources | cut -c1-900
for t in $ALL; do echo "$t, whole-chart critic: $($PY $R/pipe_critic.py keyed c_pipe2 test:runs/eval_${t}_test 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
echo "cuts done $(date +%H:%M)"
for o in "dynamics=0" "bars_guide=1.0" "bars_own=0" "stamina=null" "bars_asks=[0]"; do out="runs/fill_survey_au_$(echo $o | tr -c 'a-z0-9_\n' '_').log"; $PY $R/fill_survey.py mps b11s dynamics=1.0 "$o" -- "$WES" "${S[@]}" > $out 2>&1; echo "17 songs, $o: $(tail -1 $out | cut -c1-330)"; done
echo "finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
