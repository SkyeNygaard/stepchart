"""How often a harder difficulty of a song comes out with FEWER steps than an easier one (NOTEBOOK 11-17, after the play
set showed levels out of order). Every pair of charts of one song with different difficulties, from the whole-generator
result files (runs/endtoend_val_t2_<tag>.json); the human charts of the same songs beside ours.
  python research/scratch/level_order.py name=tag,tag,tag ..."""
import sys, json, itertools, numpy as np
for arg in sys.argv[1:]:
    name, tags = arg.split("="); out = []
    for t in tags.split(","):
        by = {}
        for c in json.load(open(f"runs/endtoend_val_t2_{t}.json"))["charts"]: by.setdefault(c["id"], []).append(c)
        pairs = [(a, b) for cs in by.values() for a, b in itertools.combinations(sorted(cs, key=lambda c: c["slot"]), 2) if a["slot"] < b["slot"]]
        near = [(a, b) for a, b in pairs if b["slot"] == a["slot"] + 1]
        out.append([100 * np.mean([b[k] < a[k] for a, b in ps]) for ps in (pairs, near) for k in ("n_human", "n_gen")] + [len(pairs)])
    h, g, hn, gn, n = np.mean(out, 0); sp = np.ptp(np.array(out)[:, 1])
    print(f"{name:18s} a harder difficulty with fewer steps than an easier one: human {h:.1f}% -> ours {g:.1f}% (seeds differ by {sp:.1f}) | next difficulty up only: {hn:.1f}% -> {gn:.1f}% | {n:.0f} pairs")
