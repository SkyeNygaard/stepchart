"""Rhythm counts of kept pipeline runs on same-tempo test songs, three-seed groups: python counts.py name=tag,tag,tag [...]"""
import sys, json, numpy as np
off = {"5208_0087", "9604_0007", "9778_0090", "5208_0056"}
K = ["bars that repeat an earlier bar's rhythm", "different bar rhythms per 100 bars", "bars filled by the chart's 4 favourite bar rhythms, %", "steps per bar: how alike a bar is to the next bar (-1..1)", "steps per 10 s follow the song's intensity (-1..1)", "on 16th notes, %", "on triplet or swung positions, %", "longest run of steps under 0.17 s apart, steps", "steps inside runs of 5+ fast steps, %", "rests of 2+ beats, per 100 beats"]
G = {a.split("=")[0]: a.split("=")[1].split(",") for a in sys.argv[1:]}
R = {t: [r for r in json.load(open(f"runs/endtoend_test_t2_{t}.json"))["charts"] if r["id"] not in off] for ts in G.values() for t in ts}
first = next(iter(R.values()))
print("same-tempo songs (" + str(len(first)) + " charts);", " | ".join(G), "| human")
print("  overlap: " + " | ".join(" ".join(f"{np.mean([r['f20'] for r in R[t]]):.3f}" for t in ts) for ts in G.values()))
print("  steps per human step, typical (B-E / Medium / H-C): " + " | ".join(" ".join("/".join(f"{np.median([r['n_gen'] / max(r['n_human'], 1) for r in R[t] if r['slot'] in sl]):.2f}" for sl in ((0, 1), (2,), (3, 4))) for t in ts) for ts in G.values()))
for nm, sl in (("up to Medium", (0, 1, 2)), ("Hard up", (3, 4))):
    for k in K:
        v = {m: [np.nanmean([r["critic"]["gen"].get(k, np.nan) for r in R[t] if r["slot"] in sl]) for t in ts] for m, ts in G.items()}
        print(f"  {nm[:12]:12s} {k[:44]:44s} " + " | ".join(" ".join(f"{x:6.2f}" for x in v[m]) + (f" (mean {np.mean(v[m]):.2f})" if len(v[m]) > 1 else "") for m in G) + f" | {np.nanmean([r['critic']['human'].get(k, np.nan) for r in first if r['slot'] in sl]):.2f}")
