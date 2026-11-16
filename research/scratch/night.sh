#!/bin/bash
# The proper version of the drums-turned-down training: separate every 8th training song (742 songs, ~1.7 h),
# continue training the timing model on them (validation songs untouched), then score it. One GPU job at a time.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
.venv/bin/python src/hear.py stems mps train 0/8 > runs/stems_train.log 2>&1; echo "separated $(ls data/hear/stems | wc -l) songs in all $(date +%H:%M)"
rm -rf runs/v3e; .venv/bin/python $S/ft_drums2.py 4000 > runs/v3e_train.log 2>&1; echo "trained $(date +%H:%M)"; grep "^== step" runs/v3e_train.log | cut -c1-100
.venv/bin/python $S/drumless.py bench v3e test 62 2>&1 | grep -v -i "warn\|self.tf\|pkg_res"
.venv/bin/python $S/drumless.py check v3e 2>&1 | grep -v -i "warn\|self.tf\|pkg_res"
cp runs/endtoend_test.json $S/endtoend_test_keep.json
.venv/bin/python src/endtoend.py 62 test placer=v3e > runs/e2e_t2_v3e.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_v3e.json; cp $S/endtoend_test_keep.json runs/endtoend_test.json
.venv/bin/python $S/judge_fair.py test t2_fin t2_v3e 2>/dev/null
echo "finished $(date +%H:%M)"
