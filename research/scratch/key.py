"""Key measures (mean, median in brackets) on the charts shared by several whole-pipeline runs: python key.py <split> <tag> [tag ...]"""
import json, sys, numpy as np
split, tags = sys.argv[1], sys.argv[2:]
R = {t: {(r["id"], r["slot"]): r for r in json.load(open(f"runs/endtoend_{split}_{t}.json"))["charts"]} for t in tags}
keys = sorted(set.intersection(*[set(v) for v in R.values()]))
M = ["on quarter notes, %", "on 8th notes, %", "on 16th notes, %", "on triplet or swung positions, %", "bars filled by the chart's 4 favourite bar rhythms, %", "different bar rhythms per 100 bars",
     "longest run of 16ths or faster, steps", "steps inside runs of 5+ fast steps, %", "steps per bar: change from one bar to the next (mean, steps)", "busiest bar vs average bar",
     "rests of 2+ beats, per 100 beats", "repeated-rhythm bars: jumps and freezes on the same steps, %", "crossed-leg steps per 100", "last step is a jump or a hold, %"]
for grp, sl in (("Beginner-Easy", (0, 1)), ("Medium", (2,)), ("Hard-Challenge", (3, 4))):
    K = [k for k in keys if k[1] in sl]
    print(f"\n{grp} ({len(K)} charts){'':34s} human        | " + " | ".join(f"{t[-12:]:>12s}" for t in tags))
    v = lambda t, w, m: [R[t][k]["critic"][w].get(m, np.nan) for k in K]
    f = lambda x: f"{np.nanmean(x):5.1f} ({np.nanmedian(x):4.1f})"
    for m in M:
        print(f"  {m[:50]:50s} {f(v(tags[0], 'human', m))} | " + " | ".join(f(v(t, 'gen', m)) for t in tags))
    print(f"  {'overlap with the human chart':50s} {'':12s} | " + " | ".join(f"{np.mean([R[t][k]['f20'] for k in K]):12.3f}" for t in tags))
    print(f"  {'steps written per human step (median)':50s} {'':12s} | " + " | ".join(f"{np.median([R[t][k]['n_gen'] / max(R[t][k]['n_human'], 1) for k in K]):12.2f}" for t in tags))
