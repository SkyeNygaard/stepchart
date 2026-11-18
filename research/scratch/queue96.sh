# 11-17 10:15 pm: can f6 decide where charts start and end without the timing network? (NOTEBOOK "Plan: let f6 decide
# where charts start and end", written before it runs). The shipped settings (fill=f6), the opening not kept empty
# (ddr_intro=false, as the site and the local tool), 62 validation songs, seed 0: A today, B fill_ends=hearing, C fill_ends=song.
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"; export SPLIT=val; clean() { grep -v -i "warn\|pkg_res"; }
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue(8[0-9]|9[0-5])\.sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
keep=runs/endtoend_val_keep96.json; cp runs/endtoend_val.json $keep
$PY src/endtoend.py 2 val ddr_intro=false fill_ends=hearing > runs/e2e_val_try96.log 2>&1 || { echo "trial FAILED: $(tail -2 runs/e2e_val_try96.log | cut -c1-300)"; cp $keep runs/endtoend_val.json; exit 1; }
echo "trial passed $(date +%H:%M:%S)"
kept() { tag=$1; mv runs/endtoend_val.json runs/endtoend_val_t2_$tag.json; rm -rf runs/eval_${tag}_val; mv songs_eval runs/eval_${tag}_val; echo "$tag done $(date +%H:%M:%S)"; }
for v in "e6a:" "e6b:fill_ends=hearing" "e6c:fill_ends=song"; do
  t=${v%%:*}; s=${v#*:}
  $PY src/endtoend.py 62 val keep=true ddr_intro=false seed=0 $s > runs/e2e_val_$t.log 2>&1 && kept $t || { echo "$t FAILED: $(tail -1 runs/e2e_val_$t.log | cut -c1-200)"; cp $keep runs/endtoend_val.json; exit 1; }
done
cp $keep runs/endtoend_val.json
echo "--- where charts start and end, against the human chart (seconds; 4 s+ early / late)"
$PY $R/ends_check.py A=e6a B=e6b C=e6c 2>&1 | clean
echo "--- near-silence, rests, stray steps"
$PY $R/rest_measures.py A=e6a B=e6b C=e6c 2>&1 | clean
echo "--- judge"; $PY $R/judge_fair.py val t2_e6a t2_e6b t2_e6c 2>&1 | clean | tail -6
$PY - e6a e6b e6c <<'PYEOF'
import json, sys, numpy as np
for t in sys.argv[1:]:
    r = json.load(open(f"runs/endtoend_val_t2_{t}.json"))["charts"]; grp = ((0, 1), (2,), (3,), (4,))
    print(f"{t}: overlap {np.mean([x['f20'] for x in r]):.3f} | steps per human step B-E / Medium / Hard / Challenge: "
          + " / ".join(f"{np.median([x['n_gen'] / x['n_human'] for x in r if x['slot'] in s]):.2f}" for s in grp) + f" | charts {len(r)}")
PYEOF
echo "--- Skye's two songs"; $PY $R/ends_songs.py 2>&1 | clean
echo "finished $(date +%H:%M)"
