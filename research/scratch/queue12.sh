#!/bin/bash
# Runs after the timing-model job has finished (one GPU job at a time): the test songs again with the measures that hear
# the song - current settings, without dynamics, with the stamina budget - then the half-bar rhythm model.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/night.sh" > /dev/null; do /bin/sleep 30; done
echo "GPU free $(date +%H:%M)"
cp runs/endtoend_test.json $S/endtoend_test_keep.json
run() { tag=$1; shift; .venv/bin/python src/endtoend.py 62 test "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json; echo "done $tag $(date +%H:%M)"; }
run fin2
run stam "stamina=$(cat runs/stamina.json)"
run dyn0 dynamics=0
cp $S/endtoend_test_keep.json runs/endtoend_test.json
.venv/bin/python $S/halfbar.py train 6000 > runs/b5_train.log 2>&1; echo "half-bar model trained $(date +%H:%M)"; grep "choices per bar" runs/b5_train.log | cut -c1-110
.venv/bin/python $S/halfbar.py eval 2>&1 | grep -v -i "warn\|self.tf\|pkg_res" | cut -c1-400
echo "finished $(date +%H:%M)"
