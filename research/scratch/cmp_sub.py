"""Compare whole-pipeline runs on the same charts: python cmp_sub.py <split> <base tag> <tag> [tag ...]. Human | base | each variant."""
import json, sys, numpy as np
split, tags = sys.argv[1], sys.argv[2:]
R = {t: {(r["id"], r["slot"]): r for r in json.load(open(f"runs/endtoend_{split}_{t}.json"))["charts"]} for t in tags}
keys = sorted(set.intersection(*[set(v) for v in R.values()]))
M = ["longest run of 16ths or faster, steps", "busiest bar vs average bar", "bars filled by the chart's 4 favourite bar rhythms, %", "steps inside runs of 5+ fast steps, %",
     "longest run of 8ths or faster, steps", "different bar rhythms per 100 bars", "steps per bar: change from one bar to the next (mean, steps)", "on triplet or swung positions, %",
     "repeated-rhythm bars with identical arrows, %", "repeated-rhythm bars with mirrored arrows, %", "bar sounds like an earlier bar: identical arrows, %", "bar in between: mirrored arrows, %",
     "repeated-rhythm bars: jumps and freezes on the same steps, %", "holds, % of steps", "crossed-leg steps per 100", "fast same-panel repeats per 100", "fast double steps per 100 steps", "bars that open with a jump, %", "jumps squeezed into fast runs, % of jumps"]
for grp, sl in (("Beginner-Medium", (0, 1, 2)), ("Hard-Challenge", (3, 4))):
    K = [k for k in keys if k[1] in sl]
    print(f"\n{grp} ({len(K)} charts){'':38s} human | " + " | ".join(f"{t[-9:]:>9s}" for t in tags))
    val = lambda t, w, m: np.nanmean([R[t][k]["critic"][w].get(m, np.nan) for k in K])
    for m in M:
        print(f"  {m[:56]:56s} {val(tags[0], 'human', m):7.2f} | " + " | ".join(f"{val(t, 'gen', m):9.2f}" for t in tags))
    print(f"  {'overlap with the human chart':56s} {'':7s} | " + " | ".join(f"{np.mean([R[t][k]['f20'] for k in K]):9.3f}" for t in tags))
    print(f"  {'steps written per human step':56s} {'':7s} | " + " | ".join(f"{np.median([R[t][k]['n_gen'] / max(R[t][k]['n_human'], 1) for k in K]):9.2f}" for t in tags))
