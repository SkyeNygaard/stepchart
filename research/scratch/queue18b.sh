#!/bin/bash
# After queue18 (one GPU job at a time): train the critics, each with something held out so we can see whether it judges
# charts or recognises fingerprints; score tonight's kept test run with them; run the draft-selection test.
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue18a.sh" > /dev/null; do /bin/sleep 20; done
echo "GPU free $(date +%H:%M)"
t() { name=$1; shift; .venv/bin/python -W ignore src/critic.py train --name $name --steps 5000 --eval-every 1000 "$@" > runs/${name}_train.log 2>&1; echo "$name: $(tail -1 runs/${name}_train.log | cut -c1-380) $(date +%H:%M)"; }
t c_dmg --kinds "arrows:0.5,shuffle:0.5,loop:0.5,shift:0.5,roll:0.5,thin:0.5,thick:0.5,jumps:0.5,other:1"     # damaged human charts and wrong audio only: never shown our charts
t c_gen --kinds "b5"                                                                                            # our half-bar model's charts only: the plain GAN discriminator (b3 and all damage unseen)
t c_all --kinds "b5:3,arrows:0.5,shuffle:0.5,shift:0.5,roll:0.5,thin:0.5,thick:0.5,other:1"                     # everything except: the loop, the added jumps, and b3's charts (held out)
t cr_all --rhythm --kinds "b5:3,shuffle:0.5,shift:0.5,roll:0.5,thin:0.5,thick:0.5,other:1"                     # rhythm only, for choosing between rhythm drafts (loop and b3 held out)
t cr_b --rhythm --kinds "b5:3,shuffle:0.5,shift:0.5,roll:0.5,thin:0.5,thick:0.5,other:1"                       # the same again: a second critic trained apart
t cr_dmg --rhythm --kinds "shuffle:0.5,loop:0.5,shift:0.5,roll:0.5,thin:0.5,thick:0.5,other:1"                 # rhythm only, never shown our charts: a referee that cannot know our fingerprints
for c in c_dmg c_gen c_all; do echo "== $c on tonight's kept test run"; .venv/bin/python -W ignore src/critic.py pipeline $c runs/eval_r16 2>&1 | tr -d '\n' | cut -c1-420; echo; done
.venv/bin/python -W ignore $S/rerank.py judge cr_all cr_b cr_dmg 2>&1 | cut -c1-360
.venv/bin/python -W ignore $S/rerank.py smc cr_all 8 mps 4 2.0 > runs/rerank_smc.log 2>&1; echo "steered drafts written $(date +%H:%M)"
.venv/bin/python -W ignore $S/rerank.py judge2 cr_all cr_b cr_dmg 2>&1 | cut -c1-360
echo "finished $(date +%H:%M)"
