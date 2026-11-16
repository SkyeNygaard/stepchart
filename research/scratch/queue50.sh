#!/bin/bash
# The whole pipeline with the authors' SMALL beat tracker (setting beats=small0), seeds 0-2, against the six baseline
# seeds. First an identity run on 8 test songs with the setting absent (the tracker is now named by a setting).
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
cp runs/endtoend_test_t2_seed.json $S/endtoend_test_keep14.json
.venv/bin/python src/endtoend.py 8 test keep=true > runs/e2e_t2_same6.log 2>&1 || { echo "identity run FAILED: $(tail -1 runs/e2e_t2_same6.log | cut -c1-200)"; cp $S/endtoend_test_keep14.json runs/endtoend_test.json; exit 1; }
same=0; diff=0; for d in songs_eval/*/; do n=$(basename "$d"); [ -f "runs/eval_seed_test/$n/$n.sm" ] || continue; if cmp -s "$d$n.sm" "runs/eval_seed_test/$n/$n.sm"; then same=$((same+1)); else diff=$((diff+1)); echo "differs: $n"; fi; done
echo "identity, songs checked: $same identical, $diff different ($(date +%H:%M))"
cp $S/endtoend_test_keep14.json runs/endtoend_test.json
if [ $diff -ne 0 ] || [ $same -lt 5 ]; then echo "STOPPED: identity failed"; exit 1; fi
one() { tag=$1; shift; .venv/bin/python src/endtoend.py 62 test keep=true "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-160)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; echo "$tag done $(date +%H:%M)"; }
for k in 0 1 2; do one smalls$k beats=small0 seed=$k; done
cp $S/endtoend_test_keep14.json runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_seed t2_seed1 t2_seed2 t2_seed3 t2_seed4 t2_seed5 t2_smalls0 t2_smalls1 t2_smalls2 2>&1 | grep -v -i "warn\|pkg_res"
.venv/bin/python -W ignore - <<'P'
import json, pickle, numpy as np, collections
idx = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
def hbpm(s):
    c = s["charts"][0]; b, t = c["beat"].astype(float), c["t"].astype(float); return 60 / np.median(np.diff(t)[np.diff(b) > 0] / np.diff(b)[np.diff(b) > 0])
grp = lambda r: "same" if abs(r - 1) < 0.04 else "half" if abs(r - 0.5) < 0.03 else "double" if abs(r - 2) < 0.1 else "other"
for nm, ts in (("large tracker (now)", ("seed", "seed1", "seed2", "seed3", "seed4", "seed5")), ("small tracker", ("smalls0", "smalls1", "smalls2"))):
    R = {t: json.load(open(f"runs/endtoend_test_t2_{t}.json")) for t in ts}; first = R[ts[0]]
    tempo = collections.Counter(grp(g["bpm"] / hbpm(idx[g["id"]])) for g in first["grids"])
    print(f"{nm}: songs by our tempo against the human's {dict(tempo)} | charts {len(first['charts'])}")
    print("   overlap " + " ".join(f"{np.mean([r['f20'] for r in R[t]['charts']]):.3f}" for t in ts) + f" (mean {np.mean([np.mean([r['f20'] for r in R[t]['charts']]) for t in ts]):.3f})"
          + " | by difficulty group (B-E / Medium / H-C), mean over seeds: " + " / ".join(f"{np.mean([np.mean([r['f20'] for r in R[t]['charts'] if r['slot'] in sl]) for t in ts]):.3f}" for sl in ((0, 1), (2,), (3, 4)))
          + " | steps per human step, typical: " + " / ".join(f"{np.mean([np.median([r['n_gen'] / max(r['n_human'], 1) for r in R[t]['charts'] if r['slot'] in sl]) for t in ts]):.2f}" for sl in ((0, 1), (2,), (3, 4))))
big = {t: {(r["id"], r["slot"]): r["f20"] for r in json.load(open(f"runs/endtoend_test_t2_{t}.json"))["charts"]} for t in ("seed", "smalls0")}
ch = collections.defaultdict(list)
for k in set(big["seed"]) & set(big["smalls0"]): ch[k[0]].append(big["smalls0"][k] - big["seed"][k])
moved = sorted(((np.mean(v), k) for k, v in ch.items()), key=lambda x: x[0]); print("songs whose overlap moved most (seed 0, small minus large):", [(k, round(float(d), 2)) for d, k in moved[:4]], "...", [(k, round(float(d), 2)) for d, k in moved[-6:]])
P
for f in smalls0 smalls1 smalls2; do echo "$f, whole-chart critic round 2: $(.venv/bin/python -W ignore $S/pipe_critic.py keyed c_pipe2 test:runs/eval_${f}_test 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
echo "finished $(date +%H:%M)"
