#!/bin/bash
# 2026-11-16 8:25 pm: (1) patch_b11 (rhythm networks told an aim / pointed by sound; read off the stock file) then identity on 8 test
# songs, seed 0, against grows0 - STOP if not equal. (2) patch_holds (every freeze ends a beat before the audio does), the same 8
# songs again: files may differ from grows0 only in freeze ends.
cd ~/Programming/ddr-chart-gen
R=research/scratch; keep=runs/endtoend_test_keep21.json; cp runs/endtoend_test.json $keep
cp src/bars.py runs/bars_before_b11.py; cp src/generate.py runs/generate_before_b11.py
.venv/bin/python $R/patch_b11.py || exit 1
.venv/bin/python -W ignore src/bars.py check 2>&1 | grep -v Warn | tail -1
.venv/bin/python -W ignore src/generate.py 2>&1 | grep -v Warn | tail -1
ident() { .venv/bin/python -W ignore $R/e2e_with.py src/endtoend.py 8 test keep=true > runs/e2e_t2_$1.log 2>&1 || { echo "$1 run FAILED: $(tail -1 runs/e2e_t2_$1.log | cut -c1-200)"; cp $keep runs/endtoend_test.json; exit 1; }
  same=0; diff=0; for d in songs_eval/*/; do n=$(basename "$d"); [ -f "runs/eval_grows0_test/$n/$n.sm" ] || continue; if cmp -s "$d$n.sm" "runs/eval_grows0_test/$n/$n.sm"; then same=$((same+1)); else diff=$((diff+1)); echo "differs: $n"; fi; done
  cp $keep runs/endtoend_test.json; echo "$1: $same identical, $diff different ($(date +%H:%M))"; }
ident ident4
if [ $diff -ne 0 ] || [ $same -lt 5 ]; then echo "STOPPED: restoring the files"; cp runs/bars_before_b11.py src/bars.py; cp runs/generate_before_b11.py src/generate.py; rm -rf songs_eval; exit 1; fi
rm -rf songs_eval
.venv/bin/python $R/patch_holds.py || exit 1
.venv/bin/python -W ignore src/generate.py 2>&1 | grep -v Warn | tail -1
ident holds8
rm -rf runs/eval_holds8_test; mv songs_eval runs/eval_holds8_test
echo "finished $(date +%H:%M)"
