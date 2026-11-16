#!/bin/bash
cd ~/Programming/ddr-chart-gen
run() { .venv/bin/python -W ignore src/flow.py 120 mps val 0.3 0.1 a4 on "$1" 0 2>&1 | grep -E "arrow model|Traceback|Error|Easy-Medium, human|repeated-rhythm|fast double|crossed|fast same|sounds like an earlier bar: (identical|mirrored)|back-and-forth|four different" | cut -c1-165; }
run 0
run 0.06
run 0.12
