#!/bin/bash
# after the library rebuild: the whole-pipeline test again, with the critic's bar-line fix
cd ~/Programming/ddr-chart-gen
n=0; until grep -q "wrote songs/index.html" data/regen.log && [ "$(grep -c 'wrote songs/index.html' data/regen.log)" -ge 3 ] || [ $n -ge 240 ]; do sleep 15; n=$((n+1)); done
.venv/bin/python -W ignore src/endtoend.py 999 test > runs/e2e_final.log 2>&1
echo done
