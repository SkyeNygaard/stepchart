#!/bin/bash
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
.venv/bin/python src/endtoend.py 62 test > runs/e2e_t2_fin.log 2>&1 && cp runs/endtoend_test.json runs/endtoend_test_t2_fin.json; echo "done fin $(date +%H:%M)"
bash $S/rebuild12.sh > $S/rebuild_1115c.log 2>&1; echo "done library $(date +%H:%M)"
