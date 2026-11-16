"""Do human jumps sit on stronger drum hits, and do human holds start on sustained notes? Validation songs, human charts.
For each chart: the average of a per-song standardised sound measure at jumps minus at single steps (and holds minus taps)."""
import sys, pickle, pathlib, numpy as np
sys.path.insert(0, "src")
from arrows import chart_arrays
from place import usable
S = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == "val" and usable(s) and s.get("q", 1) > 0]
STEMS = ["drums", "bass", "other", "vocals"]
z = lambda v: (v - v.mean()) / (v.std() + 1e-6)
res = {}
for s in S:
    f = pathlib.Path(f"data/hear/stems/{s['id']}.npy")
    if not f.exists():
        continue
    x = np.load(f).astype(np.float32)
    rise = np.stack([z(np.maximum.reduce([np.roll(x[:, k * 22 + 21], d) for d in (-2, -1, 0, 1, 2)])) for k in range(4)], 1)     # attack within 20 ms
    loud = np.stack([x[:, k * 22 + 20] for k in range(4)], 1)
    csum = np.cumsum(np.concatenate([np.zeros((1, 4), np.float32), loud]), 0)
    sustain = np.stack([z((csum[np.minimum(np.arange(len(x)) + 45, len(x))] - csum[np.minimum(np.arange(len(x)) + 5, len(x))])[:, k] / 40) for k in range(4)], 1)   # loudness 50-450 ms after
    for c in s["charts"]:
        if c["slot"] > 4:
            continue
        a = chart_arrays(c)
        t = c["t"][np.flatnonzero(c["is_step"])].astype(np.float64)
        fr = np.clip(np.round((t + s["lag"] / 100) * 100).astype(int), 0, len(x) - 1)
        jump = (a["state"] > 0).sum(1) > 1; hold = (a["state"] == 2).any(1)
        g = "Beginner-Medium" if c["slot"] < 3 else "Hard-Challenge"
        if jump.sum() >= 5 and (~jump).sum() >= 5:
            res.setdefault((g, "jump"), []).append(rise[fr[jump]].mean(0) - rise[fr[~jump]].mean(0))
        onb = np.abs(a["beat"] - np.round(a["beat"])) < 1e-3                      # same comparison among steps on the beat only
        if (jump & onb).sum() >= 5 and (~jump & onb).sum() >= 5:
            res.setdefault((g, "jump, on-beat steps only"), []).append(rise[fr[jump & onb]].mean(0) - rise[fr[~jump & onb]].mean(0))
        if hold.sum() >= 5 and (~hold).sum() >= 5:
            res.setdefault((g, "hold"), []).append(np.concatenate([sustain[fr[hold]].mean(0) - sustain[fr[~hold]].mean(0), rise[fr[hold]].mean(0) - rise[fr[~hold]].mean(0)]))
for (g, kind), rows in sorted(res.items()):
    r = np.array(rows)
    if kind.startswith("jump"):
        print(f"{g}: {kind}s vs single steps, {len(r)} charts. Attack strength at the step, in the song's own standard deviations (share of charts where jumps are higher):")
        print("   " + "   ".join(f"{STEMS[k]} {r[:, k].mean():+.2f} ({(r[:, k] > 0).mean():.0%})" for k in range(4)))
    else:
        print(f"{g}: hold starts vs taps, {len(r)} charts. Loudness over the following 0.4 s (share of charts where holds are higher):")
        print("   " + "   ".join(f"{STEMS[k]} {r[:, k].mean():+.2f} ({(r[:, k] > 0).mean():.0%})" for k in range(4)))
        print("   attack at the step:  " + "   ".join(f"{STEMS[k]} {r[:, 4 + k].mean():+.2f} ({(r[:, 4 + k] > 0).mean():.0%})" for k in range(4)))
