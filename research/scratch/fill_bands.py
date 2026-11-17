"""By level band, what the fill-in network writes on the validation charts (fill.py's chain and charts): steps per human
step and the share of steps on 16th-note positions, human against written - where does it play a level too plainly?
  GUIDE=1 python research/scratch/fill_bands.py <network> <way> [...] [seeds=1]"""
import sys
sys.path[:0] = ["src", "research/scratch"]
import numpy as np
import fill2, fill, bars
CAP = []; inner = fill2.decode
def cap(m, rows, way, seed):
    out = inner(m, rows, way, seed); CAP.extend((r, np.asarray(o, np.int64)) for r, o in zip(rows, out)); return out
fill.decode = cap; opt = dict(a.split("=") for a in fill2.ARGV[2:] if "=" in a)
S16 = sum(1 << k for k in (3, 9, 15, 21)); TRI = sum(1 << k for k in range(24) if k % 3); pop = bars.pop      # 16th lines of a half bar; positions off every 16th line (triplets, swung)
for way in [a for a in fill2.ARGV[2:] if "=" not in a]:
    CAP.clear(); fill.evaluate(fill2.ARGV[1], [way], 120, int(opt.get("seeds", 1)))
    fam = {v: k for k, v in __import__("generate").STYLES.items()}; SLOT = ("Beginner", "Easy", "Medium", "Hard", "Challenge")
    groups = [(f"levels {lo:2d}-{hi:2d}", lambda r, lo=lo, hi=hi: lo <= int(r["meter"]) <= hi) for lo, hi in ((1, 5), (6, 9), (10, 13), (14, 19))]
    if opt.get("by") in ("style", "both"):                      # by the chart's family of releases and its difficulty: is a level plain everywhere, or in one family? (both: after the level bands)
        groups = (groups if opt["by"] == "both" else []) + [(f"{fam.get(f, f)} {SLOT[sl]}", lambda r, f=f, sl=sl: int(r["style"]) == f and int(r["slot"]) == sl) for f in sorted({int(r["style"]) for r, _ in CAP}) for sl in (2, 3, 4)]
    for label, sel in groups:
        rs = [(np.asarray(r["pat"]), g) for r, g in CAP if sel(r)]; ok = [h >= 0 for h, _ in rs]
        if not rs: continue
        nh = sum(pop(h[o]).sum() for (h, _), o in zip(rs, ok)); ng = sum(pop(g[o]).sum() for (_, g), o in zip(rs, ok))
        s = lambda which, bits: 100 * sum(pop(x[which][o] & bits).sum() for x, o in zip(rs, ok)) / max(nh if which == 0 else ng, 1)
        print(f"    {label} ({len(rs):3d} charts): steps per human step {ng / max(nh, 1):.2f} | on 16th lines: human {s(0, S16):4.1f}% -> written {s(1, S16):4.1f}% | off the 16th grid: {s(0, TRI):4.1f}% -> {s(1, TRI):4.1f}%", flush=True)
