#!/bin/bash
# After the patch (bars.unread shared by cached and the exported step network; features made once per chart):
# (1) identity with the LARGE tracker named explicitly: 8 test songs must equal this morning's baseline files.
# (2) the small tracker becomes the setting (runs/meta.json "beats": "small0"; the settings before kept as meta_r19.json).
# (3) identity with the new setting: the same 8 songs must equal the small-tracker run of 14:34 (made before the patch).
# (4) export for the browser into the scratch site, with the exporter's own equality checks; its Python files as they are.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
keep=$S/endtoend_test_keep15.json; cp runs/endtoend_test.json $keep
ident() { .venv/bin/python src/endtoend.py 8 test keep=true $2 > runs/e2e_t2_ident.log 2>&1 || { echo "identity run FAILED: $(tail -1 runs/e2e_t2_ident.log | cut -c1-200)"; cp $keep runs/endtoend_test.json; return 1; }
  same=0; diff=0; for d in songs_eval/*/; do n=$(basename "$d"); [ -f "$1/$n/$n.sm" ] || continue; if cmp -s "$d$n.sm" "$1/$n/$n.sm"; then same=$((same+1)); else diff=$((diff+1)); echo "differs: $n"; fi; done
  cp $keep runs/endtoend_test.json; rm -rf songs_eval; echo "identity against $1: $same identical, $diff different ($(date +%H:%M))"; [ $diff -eq 0 ] && [ $same -ge 5 ]; }
ident runs/eval_seed_test beats=final0 || { echo "STOPPED"; exit 1; }
cp runs/meta.json runs/meta_r19.json
.venv/bin/python - <<'P'
import json
m = json.load(open("runs/meta.json")); m["beats"] = "small0"; json.dump(m, open("runs/meta.json", "w"), indent=1); print("runs/meta.json: beats =", m["beats"])
P
ident runs/eval_smalls0_test "" || { echo "STOPPED"; exit 1; }
cp runs/endtoend_test_t2_smalls0.json runs/endtoend_test.json
(time .venv/bin/python -W ignore src/export_onnx.py --out $S/site/models) 2>&1 | grep -v pkg_resources | tail -34 | cut -c1-200
.venv/bin/python -W ignore - <<'P' 2>&1 | grep -v pkg_resources | tail -8
import sys, pathlib
sys.path.insert(0, "src"); import vendor_web
vendor_web.WEB = pathlib.Path("/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad/site"); vendor_web.main(working=True)
P
cp web/worker.js $S/site/worker.js
echo "finished $(date +%H:%M)"
