#!/bin/bash
# After queue12 (one GPU job at a time): old and new timing model on the 54 test songs with the drums REALLY removed,
# then one test run with the new timing model whose charts are kept (songs_eval/) for the craft checks on the same songs.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue12.sh" > /dev/null; do /bin/sleep 30; done
echo "GPU free $(date +%H:%M)"
.venv/bin/python $S/drumfree.py bench mps 62 v3 v3e 2> runs/drumfree.log | grep -v -i "warn\|self.tf\|pkg_res" | cut -c1-300
echo "true drum removal done $(date +%H:%M)"
cp runs/endtoend_test.json $S/endtoend_test_keep.json
.venv/bin/python src/endtoend.py 62 test placer=v3e keep=true > runs/e2e_t2_v3e_keep.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_v3e_keep.json
cp $S/endtoend_test_keep.json runs/endtoend_test.json
echo "finished $(date +%H:%M)"; ls songs_eval | wc -l
