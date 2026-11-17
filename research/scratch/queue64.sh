#!/bin/bash
# 2026-11-17 (NOTEBOOK "the whole pipeline on held-out rap, K-pop and rock"): pipelines A (v3e + b11s), B (v3f + b11s),
# C (v3f + b12s), mixed rule at push 1.0, on 63 held-out songs of the new kinds, 2 seeds. Waits for queue63's network
# stage (one GPU job at a time), tries one song a kind first. runs/meta.json and src/ are not touched.
#   caffeinate -i bash research/scratch/queue64.sh
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"
while pgrep -f "follow_bench.py probs" > /dev/null; do sleep 10; done
echo "starts $(date +%H:%M)"
F=$($PY -c "import json; print(json.dumps(json.load(open('runs/feel.json'))['w']).replace(' ', ''))")
M="bars_dial=feel feel_from=2 feel=$F dynamics=1.0"
run() { tag=$1; shift; $PY $R/kind_e2e.py run $tag "$@" > runs/kind_e2e_$tag.log 2>&1 && echo "$tag done $(date +%H:%M)" || { echo "$tag FAILED: $(tail -1 runs/kind_e2e_$tag.log | cut -c1-300)"; return 1; }; }
run trial 1 bars=b11s $M seed=0 || exit 1
$PY $R/kind_e2e.py table trial=trial 2>&1 | grep -v -i "warn\|pkg_res"
$PY -c "import json, sys; r = json.load(open('runs/kind_e2e_trial.json')); m = sum(x['f20'] for x in r) / len(r); print(f'trial: {len(r)} charts, overlap {m:.3f}'); sys.exit(m < 0.3)" || { echo "trial overlap under 0.3: something is misaligned, STOPPED"; exit 1; }
for k in 0 1; do run a$k bars=b11s $M seed=$k; run b$k placer=v3f bars=b11s $M seed=$k; run c$k placer=v3f bars=b12s $M seed=$k; done
$PY $R/kind_e2e.py table "A v3e+b11s=a0,a1" "B v3f+b11s=b0,b1" "C v3f+b12s=c0,c1" 2>&1 | grep -v -i "warn\|pkg_res"
echo "finished $(date +%H:%M); free: $(df -h . | tail -1 | awk '{print $4}')"
