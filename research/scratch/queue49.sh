#!/bin/bash
# (1) the authors' small beat tracker over the 499 held-out songs, then the tempo-grid table for it beside the tracker in
# use. (2) once the rejected trial code is out of the generator (flag file), an identity run on 8 test songs.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
.venv/bin/python -W ignore $S/beats_alt.py track small0 data/beats_small0 mps 2>&1 | grep -v pkg_resources | tail -2
.venv/bin/python -W ignore $S/beats_alt.py check data/beats_small0 2>&1 | grep -v pkg_resources
echo "== tracker table done $(date +%H:%M)"
while [ ! -f $S/edits_done ]; do /bin/sleep 5; done
cp runs/endtoend_test_t2_seed.json $S/endtoend_test_keep13.json
.venv/bin/python src/endtoend.py 8 test keep=true > runs/e2e_t2_same5.log 2>&1 || { echo "identity run FAILED: $(tail -1 runs/e2e_t2_same5.log | cut -c1-200)"; cp $S/endtoend_test_keep13.json runs/endtoend_test.json; exit 1; }
same=0; diff=0; for d in songs_eval/*/; do n=$(basename "$d"); [ -f "runs/eval_seed_test/$n/$n.sm" ] || continue; if cmp -s "$d$n.sm" "runs/eval_seed_test/$n/$n.sm"; then same=$((same+1)); else diff=$((diff+1)); echo "differs: $n"; fi; done
cp $S/endtoend_test_keep13.json runs/endtoend_test.json; rm -rf songs_eval
echo "identity after the tidy-up, songs checked: $same identical, $diff different ($(date +%H:%M))"
