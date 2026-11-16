#!/bin/bash
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
$PY -W ignore src/bars.py prep mps > data/bars48_prep.log 2>&1 || { echo "prep failed"; tail -5 data/bars48_prep.log; exit 1; }
$PY -W ignore src/bars.py train mps --name b2 --grid 48 --styles-from b1 > runs/b2_train.log 2>&1 || { echo "train failed"; tail -5 runs/b2_train.log; exit 1; }
$PY -W ignore src/bars.py eval mps --name b2 > runs/b2_eval.log 2>&1 || { echo "eval b2 failed"; tail -5 runs/b2_eval.log; exit 1; }
$PY -W ignore src/bars.py eval mps --name b1 > runs/b1_eval48.log 2>&1 || { echo "eval b1 failed"; tail -5 runs/b1_eval48.log; exit 1; }
echo finished
