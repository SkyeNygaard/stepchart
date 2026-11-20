#!/bin/bash
# 11-20: put a trained writer on the LOCAL site's Method picker (WEBSITE.md, "Methods side by side"). Processor only.
#   bash research/scratch/site_add.sh <id> <settings.json> [wait-for: a file that must exist first]
cd ~/Programming/ddr-chart-gen
id=$1; meta=$2; need=$3
if [ -n "$need" ]; then while [ ! -f "$need" ] || pgrep -f "fill.py train $(python3 -c "import json;print(json.load(open('$meta'))['fill'])")" > /dev/null; do sleep 20; done; fi
echo "export $id starts $(date +%H:%M)"
.venv/bin/python -W ignore src/export_onnx.py --half --meta "$meta" --as "$id" 2>&1 | grep -v -i "warn\|pkg_res" | grep -E "^  (ok|FAIL|fail)|Traceback|Error" | awk '{c[$1]++} END {for (k in c) print "  parity lines " k ": " c[k]}'
.venv/bin/python -B -W ignore src/site_methods.py 2>&1 | tail -2
.venv/bin/python -B -W ignore src/vendor_web.py --working 2>&1 | tail -1
echo "export $id finished $(date +%H:%M)"
