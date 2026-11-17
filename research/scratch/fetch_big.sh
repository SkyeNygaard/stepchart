#!/bin/bash
# The large packs (fetch_more.py BIG), one retry of their failures, then - once fetch_rest.sh has finished its own
# spectrograms - spectrograms for these too (src/prep.py skips songs already done).
cd ~/Programming/ddr-chart-gen
.venv/bin/python research/scratch/fetch_more.py big > data/fetch_variety3.log 2>&1
.venv/bin/python research/scratch/fetch_more.py big retry >> data/fetch_variety3.log 2>&1
while pgrep -f "research/scratch/fetch_rest.sh" > /dev/null; do sleep 20; done
echo "big downloads finished $(date +%H:%M): $(grep -c 'files kept' data/fetch_variety3.log) packs; $(grep -h 'FAILED\|BAD ZIP\|stopping' data/fetch_variety3.log | tr '\n' ';')"
.venv/bin/python -W ignore src/prep.py 2>&1 | tail -1
echo "prep finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
