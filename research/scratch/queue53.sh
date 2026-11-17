#!/bin/bash
# Four drafts are now the setting, and the generator asks for each level's timing just before its rhythm (patch_late).
# (1) identity: 8 test songs must equal the four-draft run of 15:07 (made before the patch, drafts set on the command line).
# (2) export for the browser with its equality checks; the test site gets the Python files and scripts as they are now.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
keep=$S/endtoend_test_keep17.json; cp runs/endtoend_test_t2_d4s0.json $keep
.venv/bin/python src/endtoend.py 8 test keep=true > runs/e2e_t2_ident.log 2>&1 || { echo "identity run FAILED: $(tail -1 runs/e2e_t2_ident.log | cut -c1-200)"; cp $keep runs/endtoend_test.json; exit 1; }
same=0; diff=0; for d in songs_eval/*/; do n=$(basename "$d"); [ -f "runs/eval_d4s0_test/$n/$n.sm" ] || continue; if cmp -s "$d$n.sm" "runs/eval_d4s0_test/$n/$n.sm"; then same=$((same+1)); else diff=$((diff+1)); echo "differs: $n"; fi; done
cp $keep runs/endtoend_test.json; rm -rf songs_eval; echo "identity against the four-draft run: $same identical, $diff different ($(date +%H:%M))"
if [ $diff -ne 0 ] || [ $same -lt 5 ]; then echo "STOPPED"; exit 1; fi
(time .venv/bin/python -W ignore src/export_onnx.py --out $S/site/models) 2>&1 | grep -v pkg_resources | grep -E "ok  |FAIL|real|do not match" | cut -c1-200
.venv/bin/python -W ignore - <<'P' 2>&1 | grep -v pkg_resources | tail -1
import sys, pathlib
sys.path.insert(0, "src"); import vendor_web
vendor_web.WEB = pathlib.Path("/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad/site"); vendor_web.main(working=True)
P
cp web/worker.js web/placer.js web/app.js web/index.html $S/site/
echo "finished $(date +%H:%M)"
