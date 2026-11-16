#!/bin/bash
# After queue18b: the "dynamics" setting at 1.5 and 2.0 on the 54 test songs (today 1.0: steps per 10 s follow the song's intensity at +0.70, human charts +0.77).
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue18b.sh" > /dev/null; do /bin/sleep 20; done
echo "GPU free $(date +%H:%M)"
cp runs/endtoend_test.json $S/endtoend_test_r16.json
run() { tag=$1; shift; .venv/bin/python src/endtoend.py 62 test "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json; echo "done $tag $(date +%H:%M)"; }
run dyn15 dynamics=1.5
run dyn20 dynamics=2.0
cp $S/endtoend_test_r16.json runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_r16 t2_dyn15 t2_dyn20 2>&1 | grep -v -i warn
.venv/bin/python -W ignore $S/fit_cmp.py t2_r16 t2_dyn15 t2_dyn20 2>&1 | grep -E "^t2|follow|spread|audible" | cut -c1-330
echo "finished $(date +%H:%M)"
