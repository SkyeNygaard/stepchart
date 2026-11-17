#!/bin/bash
# 2026-11-16 7:25 pm: dial_check on 16 of Skye's full songs, three conditions, CPU (beside queue57, which has the GPU). NOTEBOOK "what makes the full-song streams".
cd ~/Programming/ddr-chart-gen
S=()
for s in "Alright" "King Kunta" "LOVE. (FEAT. ZACARI.)" "i" "A Tale of 2 Citiez" "G.O.M.D." "No Role Modelz" "Killers" "Change" "These Walls" "Numb (Linkin Park Cover)" "Neighbors" "HUMBLE." "This Year" "Neon Laser Horizon" "Sin Dancing"; do S+=("songs/$s/$s.ogg"); done
for c in ${CONDS:-now nodial nopush both nobudget plain}; do
  nice -n 10 .venv/bin/python -W ignore research/scratch/dial_check.py ${DEV:-cpu} $c b5 "${S[@]}" > runs/dial_check_$c.log 2>&1 || echo "$c FAILED: $(tail -2 runs/dial_check_$c.log)"
  echo "$c done $(date +%H:%M)"
done
