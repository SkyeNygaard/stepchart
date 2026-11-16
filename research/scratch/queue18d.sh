#!/bin/bash
# After queue18c: the rhythm critic choosing among the generator's drafts, in the whole pipeline on the 54 test songs.
# crit4: of the four drafts closest to the typical step count, the critic's favourite. crit8: its favourite of all eight.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue18c.sh" > /dev/null; do /bin/sleep 20; done
echo "GPU free $(date +%H:%M)"
cp runs/endtoend_test.json $S/endtoend_test_r16.json
run() { tag=$1; shift; .venv/bin/python src/endtoend.py 62 test keep=true "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json
        mkdir -p runs/eval_$tag; for d in songs_eval/*/; do n=$(basename "$d"); mkdir -p "runs/eval_$tag/$n" && cp "$d"/*.sm "$d"/info.json "runs/eval_$tag/$n/" 2>/dev/null; done; echo "done $tag $(date +%H:%M)"; }
run crit4 bars_critic=cr_all
run crit8 bars_critic=cr_all bars_critic_keep=8
cp $S/endtoend_test_r16.json runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_r16 t2_crit4 t2_crit8 2>&1 | grep -v -i warn
.venv/bin/python -W ignore $S/spread.py t2_r16 t2_crit4 t2_crit8 2>&1 | cut -c1-300
for t in r16 crit4 crit8; do echo "== $t: steps per human step, and the critic that never saw our charts"; grep -E "^(Beginner|Easy|Medium|Hard|Challenge) " runs/e2e_t2_$t.log | head -5 | cut -c1-58; .venv/bin/python -W ignore src/critic.py pipeline c_dmg runs/eval_$t 2>&1 | tr -d '\n' | cut -c1-330; echo
  awk '/Hard-Challenge \(72/{f=1} f' runs/e2e_t2_$t.log | grep -E "favourite|different bar rhythms|triplet|repeat an earlier|on 16th" | cut -c1-100; done
echo "finished $(date +%H:%M)"
