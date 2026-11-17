#!/bin/bash
# After the two fetch_more workers: the packs found by artist (rap-heavy and broad), then one retry of failed downloads,
# then spectrograms for everything new (src/prep.py skips songs already done).
cd ~/Programming/ddr-chart-gen
while pgrep -f "fetch_more.py$" > /dev/null || pgrep -f "fetch_more.py reverse" > /dev/null; do sleep 15; done
.venv/bin/python research/scratch/fetch_more.py more >> data/fetch_variety.log 2>&1
.venv/bin/python research/scratch/fetch_more.py retry >> data/fetch_variety.log 2>&1
.venv/bin/python research/scratch/fetch_more.py retry >> data/fetch_variety.log 2>&1
echo "downloads finished $(date +%H:%M): $(grep -c 'files kept' data/fetch_variety.log data/fetch_variety2.log | tr '\n' ' ') packs; failed: $(grep -h 'FAILED\|BAD ZIP' data/fetch_variety.log data/fetch_variety2.log | tr '\n' ';')"
.venv/bin/python -W ignore src/prep.py 2>&1 | tail -1
echo "prep finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
