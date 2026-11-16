#!/bin/bash
# The library with the settings adopted at 5 am (freeze-length model, per-song character, dials), fresh blind pairs first;
# then the critic's third round: our models' charts again, a fresh fingerprint critic against them, and what it keys on.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue27.sh" > /dev/null; do /bin/sleep 20; done
if grep -q Blind songs/ratings.jsonl 2>/dev/null; then echo "blind pairs already rated: left alone"; else
  rm -rf songs/Blind\ 0[1-6] songs/blind_key.json
  .venv/bin/python -W ignore src/blindtest.py make songs=6 levels=6,10 > runs/blind_make.log 2>&1; echo "blind pairs: $(tail -1 runs/blind_make.log | cut -c1-60) $(date +%H:%M)"; fi
bash $S/rebuild12.sh; echo "library rebuilt $(date +%H:%M)"
for f in lib15 dead stamina2; do .venv/bin/python -W ignore $S/$f.py > $S/lib_after18_$f.txt 2>&1; done; echo "library statistics done $(date +%H:%M)"
for sp in val train; do [ -f data/critic/${sp}_fake_r2.pkl ] || cp data/critic/${sp}_fake.pkl data/critic/${sp}_fake_r2.pkl; done
.venv/bin/python -W ignore src/critic.py fakes val 100000 mps > runs/critic_fakes_val3.log 2>&1; .venv/bin/python -W ignore src/critic.py fakes train 3000 mps > runs/critic_fakes_train3.log 2>&1; echo "round 3 fakes $(date +%H:%M)"
echo "the round-2 fingerprint critic on the new charts: $(.venv/bin/python -W ignore src/critic.py eval --name c_gen2 --device cpu 2>&1 | grep -E '"b5"|"b3"' | tr -d '\n')"
.venv/bin/python -W ignore src/critic.py train --name c_gen3 --kinds b5 --steps 5000 --eval-every 1000 > runs/c_gen3_train.log 2>&1; echo "c_gen3: $(tail -1 runs/c_gen3_train.log | cut -c1-330) $(date +%H:%M)"
.venv/bin/python -W ignore $S/keyed.py c_gen3 2>&1 | cut -c1-260
echo "finished $(date +%H:%M)"
