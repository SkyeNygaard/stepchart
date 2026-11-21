#!/bin/bash
# 11-21 (NOTEBOOK "Check: does removing the freeze model bring a giveaway back?", written before it runs). New (f11) with
# hold_model null (runs/meta_f11.json now has it) writes the 62 test songs three times; judged with f11 as it was (h1).
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"; export SPLIT=val
while pgrep -f "fill.py train" > /dev/null || pgrep -f "queue11[0-3].sh" > /dev/null || pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null; do sleep 30; done
[ "$(df -g /System/Volumes/Data | tail -1 | awk '{print $4}')" -ge 25 ] || { echo "under 25 GB free: not started"; exit 1; }
echo "starts $(date +%H:%M)"
keep=runs/endtoend_val_keep114.json; cp runs/endtoend_val.json $keep
over=$(.venv/bin/python -c "import json; m=json.load(open('runs/meta_f11.json')); print(' '.join(k + '=' + json.dumps(m[k]).replace(' ', '') for k in ('fill','fill_ends','fill_quiet','level_peak','hold_model')) + ' fill_refit=null')")
for k in 0 1 2; do
  $PY src/endtoend.py 62 val keep=true seed=$k $over > runs/e2e_val_f11nfs$k.log 2>&1 || { echo "f11nfs$k FAILED: $(tail -3 runs/e2e_val_f11nfs$k.log | cut -c1-300)"; cp $keep runs/endtoend_val.json; continue; }
  mv runs/endtoend_val.json runs/endtoend_val_t2_f11nfs$k.json; rm -rf runs/eval_f11nfs${k}_val; mv songs_eval runs/eval_f11nfs${k}_val; echo "f11nfs$k done $(date +%H:%M:%S)"
done
cp $keep runs/endtoend_val.json
$PY $R/judge_fair.py val t2_dwn0 t2_dwn1 t2_dwn2 t2_now107s0 t2_now107s1 t2_now107s2 t2_f11s0 t2_f11s1 t2_f11s2 t2_f11nfs0 t2_f11nfs1 t2_f11nfs2 2>&1 | grep -v -i "warn\|pkg_res" | tail -14
for k in 0 1 2; do echo "f11nfs$k, whole-chart critic: $($PY $R/pipe_critic.py keyed c_pipe2 val:runs/eval_f11nfs${k}_val 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
find runs/eval_f11nfs?_val -name "*.ogg" -delete
echo "finished $(date +%H:%M)"
