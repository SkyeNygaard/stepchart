#!/bin/bash
# After the rebuild and critic round 3: (1) where the time goes for one song, with fewer drafts per level as options;
# (2) the whole pipeline with 4 drafts per level instead of 8; (3) with the rhythm model shown its own easier chart (b7).
cd ~/Programming/ddr-chart-gen
S=/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad
while pgrep -f "scratchpad/queue28.sh" > /dev/null; do /bin/sleep 20; done
echo "GPU free $(date +%H:%M)"
.venv/bin/python -W ignore $S/profile_song.py > runs/profile_song.log 2>&1; tail -8 runs/profile_song.log | cut -c1-420; echo "profile done $(date +%H:%M)"
cp runs/endtoend_test.json $S/endtoend_test_h1sj.json
for v in "d4 bars_asks=[-1,0,1,3]" "b7 bars=b7"; do set -- $v
  t0=$(date +%s); .venv/bin/python src/endtoend.py 62 test "$2" > runs/e2e_t2_$1.log 2>&1 && mv runs/endtoend_test.json runs/endtoend_test_t2_$1.json; echo "$1 run done $(date +%H:%M), $(( $(date +%s) - t0 )) s"
done
cp $S/endtoend_test_h1sj.json runs/endtoend_test.json
.venv/bin/python -W ignore $S/judge_fair.py test t2_h1sj t2_d4 t2_b7 2>&1 | grep -v -i warn
.venv/bin/python -W ignore - <<'P'
import json, numpy as np
K = ["bars filled by the chart's 4 favourite bar rhythms, %", "different bar rhythms per 100 bars", "on 16th notes, %", "on triplet or swung positions, %", "bars that repeat an earlier bar's rhythm", "longest run of steps under 0.17 s apart, steps", "steps per 10 s follow the song's intensity (-1..1)"]
for tag in ("t2_h1sj", "t2_d4", "t2_b7"):
    R = json.load(open(f"runs/endtoend_test_{tag}.json"))["charts"]
    print(tag, "steps written per human step (typical): " + ", ".join(f"{nm} {np.median([r['n_gen'] / max(r['n_human'], 1) for r in R if r['slot'] in sl]):.3f}" for nm, sl in (("Beginner-Easy", (0, 1)), ("Medium", (2,)), ("Hard-Challenge", (3, 4)))))
    for nm, sl in (("Beginner-Medium", (0, 1, 2)), ("Hard-Challenge", (3, 4))):
        print("   ", nm, " | ".join(f"{k[:34]}: human {np.nanmean([r['critic']['human'].get(k, np.nan) for r in R if r['slot'] in sl]):.2f}, ours {np.nanmean([r['critic']['gen'].get(k, np.nan) for r in R if r['slot'] in sl]):.2f}" for k in K))
P
echo "finished $(date +%H:%M)"
