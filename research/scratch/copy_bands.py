"""Does the network itself repeat and copy less than a human at the hard levels, written from nothing? (NOTEBOOK 11-17,
"Plan: copying by level band".) The standard harness (fill2 <net> write, CODE=level GUIDE=1, 382 validation charts,
two seeds); the written charts are kept in runs/free_<net>.pkl. Per level band, human -> written:
  sound-alike   half bars equal to the earlier half bar that sounds most alike (where both are inside the grid), %
  repeats       bars repeating a rhythm from 1, 2, 4 or 8 bars back (busy bars), per 100 bars
  rhythms       different busy bar rhythms per 100 busy bars
  env CODE=level GUIDE=1 python research/scratch/copy_bands.py f5"""
import sys, os, pickle
sys.path[:0] = ["src", "research/scratch"]
NAME = sys.argv[1]; sys.argv = ["fill2.py", NAME, "write", "seeds=2"]
import numpy as np
import fill2, fill, halfbar

out = f"runs/free_{NAME}.pkl"
rows = pickle.load(open(f"{fill.DATA}/val.pkl", "rb"))                               # the charts fill.evaluate picks
ok = lambda r: np.mean(np.asarray(r["pat"]) >= 0) > 0.9 and len(r["pat"]) >= 32
songs = sorted({r["song"] for r in rows}); good = [s for s in songs if all(ok(r) for r in rows if r["song"] == s)]; keep = set(good[::max(1, len(good) // 120)][:120])
if not os.path.exists(out):
    seen, orig = [], halfbar.whole
    halfbar.whole = lambda h: seen.append(np.asarray(h)) or orig(h)                    # (the style tables call it too: the written charts are the last 2n)
    fill.decode = fill2.decode; fill.evaluate(NAME, ["write"], 120, 2, "val")
    n = sum(r["song"] in keep for r in rows); pickle.dump([seen[-2 * n:-n], seen[-n:]], open(out, "wb"))
fill.prepare(rows); R = [r for r in rows if r["song"] in keep]; G = pickle.load(open(out, "rb")); human = [np.asarray(r["pat"]) for r in R]
assert all(len(g) == len(h) for g, h in zip(G[0], human)); meter = np.array([int(r["meter"]) for r in R])


def alike(xs, sel, lo=-9.0):                                       # lo: only sound-alikes at least this alike (0.9: strongly)
    num = den = 0
    for x, r, h, s in zip(xs, R, human, sel):
        if not s: continue
        t = np.asarray(r["twin"]); a = np.asarray(r["alike"]).reshape(len(t), -1)[:, 0]
        on = (t >= 0) & (h >= 0) & (h[np.maximum(t, 0)] >= 0) & (a >= lo); num += (x[on] == x[t[on]]).sum(); den += on.sum()
    return 100 * num / max(den, 1)


D = lambda xs: np.array([halfbar.describe48(halfbar.whole(np.where(h >= 0, x, -1)), 48) for x, h in zip(xs, human)])
Dh, Dg = D(human), [D(g) for g in G]
print(f"{NAME}: {len(R)} validation charts, two seeds written from nothing; human -> written (the two seeds)")
for a, b in ((1, 5), (6, 9), (10, 13), (14, 19)):
    s = (meter >= a) & (meter <= b)
    print(f"  levels {a:2d}-{b:2d} ({s.sum():3d} charts): sound-alike {alike(human, s):4.1f}% -> {' / '.join(f'{alike(g, s):4.1f}' for g in G)}%, "
          f"strongly alike {alike(human, s, 0.9):4.1f}% -> {' / '.join(f'{alike(g, s, 0.9):4.1f}' for g in G)}% | "
          f"repeats per 100 bars {Dh[s, 9].mean():4.1f} -> {' / '.join(f'{d[s, 9].mean():4.1f}' for d in Dg)} | "
          f"different rhythms per 100 bars {Dh[s, 1].mean():4.1f} -> {' / '.join(f'{d[s, 1].mean():4.1f}' for d in Dg)}", flush=True)
