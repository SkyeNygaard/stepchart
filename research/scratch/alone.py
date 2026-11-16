"""Capacity check: the bar model alone, on the human chart's own bar lines, tempo, level and timing-model features.
Is it already too square / too samey on hard charts? python alone.py [temp ...]"""
import sys, pickle, numpy as np, torch
sys.path.insert(0, "src")
import bars
dev = torch.device("mps"); model, ck = bars.load_model("b2", dev); st, P = ck["styles"], ck["P"]
va = [r for r in pickle.load(open(f"{bars.DATA}/val.pkl", "rb")) if np.mean(r["pat"] >= 0) > 0.9 and len(r["pat"]) >= 16 and r["slot"] >= 2]
va = va[:: max(len(va) // 450, 1)]
rng = np.random.default_rng(0); song_code = {}
for r in va:
    r["own_code"] = bars.style_code(r["pat"], r["slot"], st, P); r["drawn"] = song_code.setdefault(r["song"], int(rng.choice(bars.NSTYLE, p=st["share"])) + 1)
odd = sum(1 << (3 * k) for k in range(1, 16, 2)); q4 = sum(1 << (12 * k) for k in range(4))
def stats(pat):
    p = np.maximum(np.asarray(pat, np.int64), 0); n = max(bars.pop(p).sum(), 1); d = bars.describe(pat, 48)
    bits = ((p[:, None] >> (3 * np.arange(16))) & 1).astype(bool).ravel(); best = cur = 0
    for b in np.r_[bits, False]:
        cur = cur + 1 if b else 0; best = max(best, cur)
    return [100 * bars.pop(p & odd).sum() / n, 100 * bars.pop(p & q4).sum() / n, d[8], d[1], best, d[11], d[5]]
names = ["16th notes %", "quarter notes %", "4 favourites %", "different per 100", "longest 16th run", "triplet/swung %", "steps per bar"]
slot = np.array([r["slot"] for r in va])
def table(label, G):
    D = np.array([stats(g) for g in G])
    for k, nm in ((2, "Medium"), (3, "Hard"), (4, "Challenge")):
        print(f"  {label:34s} {nm:9s} " + " | ".join(f"{D[slot == k, j].mean():5.1f} ({np.median(D[slot == k, j]):5.1f})" for j in range(len(names))), flush=True)
print(f"{len(va)} validation charts ({(slot == 2).sum()} Medium, {(slot == 3).sum()} Hard, {(slot == 4).sum()} Challenge); mean (median)")
print(f"  {'':44s} " + " | ".join(f"{n[:13]:>13s}" for n in names))
table("human charts", [r["pat"] for r in va])
for temp in [float(x) for x in sys.argv[1:]] or [1.0]:
    table(f"model, human's own style, draw {temp}", bars.write_rhythms(model, ck, [dict(r, code=r["own_code"]) for r in va], dev, temp=temp, seed=1))
    table(f"model, style drawn per song, draw {temp}", bars.write_rhythms(model, ck, [dict(r, code=r["drawn"]) for r in va], dev, temp=temp, seed=1))
table("model, drawn style x1.5, draw 1.0", bars.write_rhythms(model, ck, [dict(r, code=r["drawn"], guide=1.5) for r in va], dev, seed=1))
