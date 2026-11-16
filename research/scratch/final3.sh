#!/bin/bash
cd ~/Programming/ddr-chart-gen
PY=.venv/bin/python
$PY -W ignore src/endtoend.py 999 test echo_mirror=0 echo_copy=0 > runs/e2e_test_noecho.log 2>&1; cp runs/endtoend_test.json runs/endtoend_test_noecho.json
$PY -W ignore src/endtoend.py 999 test > runs/e2e_final.log 2>&1; cp runs/endtoend_test.json runs/endtoend_test_final.json
$PY -W ignore src/library.py data/my_picks.tsv mps > data/regen.log 2>&1
$PY -W ignore src/library.py data/demo_audio mps >> data/regen.log 2>&1
for f in "Music/2014 Forest Hills Drive/09 No Role Modelz.mp3" "Music/Kendrick Lamar - DAMN. (2017) [Mp3~320kbps]/Kendrick Lamar - DAMN. (2017)/08 HUMBLE..mp3" "Music/Kendrick Lamar - DAMN. (2017) [Mp3~320kbps]/Kendrick Lamar - DAMN. (2017)/10 LOVE. (FEAT. ZACARI.).mp3" "Music/Mountain Goats/The Mountain Goats_03_This Year.mp3"; do
  for k in vocals drums; do $PY -W ignore src/generate.py "$f" --follow $k 2>&1 | grep -E '"title"|Traceback|Error' >> data/regen.log; done
done
$PY -W ignore src/library.py >> data/regen.log 2>&1
echo finished
