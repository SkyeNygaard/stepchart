#!/bin/bash
# After v4's training (queue55). Rules written before: NOTEBOOK.md, speed section ("Half-size weights, the fair test";
# "Timing model v4"). (1) identity: today's code through e2e_with.py with no changes, 8 test songs, seed 0, against the
# grows0 run; if it differs, today's code runs seeds 0-2 again as the comparison. (2) 16-bit weights, seeds 0-2.
# (3) v4 alone, drums on and off (drumless.py bench), v3e beside it. (4) v4 through the whole pipeline, seeds 0-2.
cd ~/Programming/ddr-chart-gen
R=research/scratch
while pgrep -f "queue55.sh" > /dev/null; do /bin/sleep 10; done
echo "starts $(date +%H:%M)"
keep=runs/endtoend_test_keep19.json; cp runs/endtoend_test.json $keep
W() { .venv/bin/python -W ignore $R/e2e_with.py "$@"; }
W src/endtoend.py 8 test keep=true > runs/e2e_t2_ident2.log 2>&1 || { echo "identity run FAILED: $(tail -1 runs/e2e_t2_ident2.log | cut -c1-200)"; cp $keep runs/endtoend_test.json; exit 1; }
same=0; diff=0; for d in songs_eval/*/; do n=$(basename "$d"); [ -f "runs/eval_grows0_test/$n/$n.sm" ] || continue; if cmp -s "$d$n.sm" "runs/eval_grows0_test/$n/$n.sm"; then same=$((same+1)); else diff=$((diff+1)); echo "differs: $n"; fi; done
cp $keep runs/endtoend_test.json; rm -rf songs_eval; echo "identity, today's code: $same identical, $diff different ($(date +%H:%M))"
one() { tag=$1; fl=$2; shift 2; W $fl src/endtoend.py 62 test keep=true "$@" > runs/e2e_t2_$tag.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$tag.json || { echo "$tag FAILED: $(tail -1 runs/e2e_t2_$tag.log | cut -c1-160)"; return 1; }; rm -rf runs/eval_${tag}_test; mv songs_eval runs/eval_${tag}_test; echo "$tag done $(date +%H:%M)"; }
ctl=grows; if [ $diff -ne 0 ] || [ $same -lt 5 ]; then echo "not identical: today's code at full precision is the comparison"; ctl=now; for k in 0 1 2; do one now$k "" seed=$k; done; fi
for k in 0 1 2; do one half$k half seed=$k; done
W v4 $R/drumless.py bench v4 test > runs/drumless_v4.log 2>&1; W $R/drumless.py bench v3e test > runs/drumless_v3e.log 2>&1
grep -h -A4 "^model" runs/drumless_v4.log runs/drumless_v3e.log
for k in 0 1 2; do one v4s$k v4 placer=v4 seed=$k; done
cp $keep runs/endtoend_test.json
.venv/bin/python -W ignore $R/judge_fair.py test t2_${ctl}0 t2_${ctl}1 t2_${ctl}2 t2_half0 t2_half1 t2_half2 t2_v4s0 t2_v4s1 t2_v4s2 2>&1 | grep -v -i "warn\|pkg_res"
.venv/bin/python -W ignore $R/counts.py "full precision=${ctl}0,${ctl}1,${ctl}2" "16-bit=half0,half1,half2" "v4=v4s0,v4s1,v4s2" 2>&1 | grep -v pkg_resources
CTL=$ctl .venv/bin/python -W ignore - <<'P'
import json, os, numpy as np
c = os.environ["CTL"]; G = {"full precision": (c + "0", c + "1", c + "2"), "16-bit": ("half0", "half1", "half2"), "v4": ("v4s0", "v4s1", "v4s2")}
R = {t: json.load(open(f"runs/endtoend_test_t2_{t}.json"))["charts"] for ts in G.values() for t in ts}
print("all 54 songs;", " | ".join(G))
print("  overlap: " + " | ".join(" ".join(f"{np.mean([r['f20'] for r in R[t]]):.3f}" for t in ts) for ts in G.values()))
print("  steps per human step, typical (B-E / Medium / H-C): " + " | ".join(" ".join("/".join(f"{np.median([r['n_gen'] / max(r['n_human'], 1) for r in R[t] if r['slot'] in sl]):.2f}" for sl in ((0, 1), (2,), (3, 4))) for t in ts) for ts in G.values()))
arrowish = lambda k: any(w in k for w in ("arrows", "double", "crossed", "twisted", "same-panel", "jump", "foot", "holds", "back-and-forth", "four different", "freeze", "panel"))
K = sorted(k for k in R[c + "0"][0]["critic"]["gen"] if arrowish(k) and k in R[c + "0"][0]["critic"]["human"])
for nm, sl in (("up to Medium", (0, 1, 2)), ("Hard up", (3, 4))):
    for k in K:
        v = {m: [np.nanmean([r["critic"]["gen"].get(k, np.nan) for r in R[t] if r["slot"] in sl]) for t in ts] for m, ts in G.items()}
        print(f"  {nm[:12]:12s} {k[:52]:52s} " + " | ".join(" ".join(f"{x:6.2f}" for x in v[m]) + f" (mean {np.mean(v[m]):.2f})" for m in G) + f" | {np.nanmean([r['critic']['human'].get(k, np.nan) for r in R[c + '0'] if r['slot'] in sl]):.2f}")
P
for f in half0 half1 half2 v4s0 v4s1 v4s2; do echo "$f, whole-chart critic round 2: $(.venv/bin/python -W ignore $R/pipe_critic.py keyed c_pipe2 test:runs/eval_${f}_test 2>&1 | grep 'ranks the human' | cut -c60-200)"; done
echo "finished $(date +%H:%M)"
