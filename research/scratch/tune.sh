#!/bin/bash
cd ~/Programming/ddr-chart-gen
run() { .venv/bin/python -W ignore src/flow.py 120 mps val "$1" "$2" a4 2>&1 | grep -E "arrow model|Traceback|Error|Easy-Medium|fast same|fast double|crossed|jumps|sounds like an earlier bar: (identical|mirrored)" | cut -c1-165; }
run 0 0
run 0.7 0.15
run 1.4 0.15
run 1.4 0.3
