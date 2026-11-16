"""The linked bar model alone, on the human chart's own bar lines: shown the human's next easier chart, does it build on it the way humans do,
and are its charts as varied as human ones? python alone_link.py <model>"""
import sys, pickle, numpy as np, torch
sys.path.insert(0, "src")
import bars
dev = torch.device("mps"); model, ck = bars.load_model(sys.argv[1], dev); st, P = ck["styles"], ck["P"]
rows = [r for r in pickle.load(open(f"{bars.DATA}/val.pkl", "rb"))]; bars.link(rows, P)
va = [r for r in rows if np.mean(r["pat"] >= 0) > 0.9 and len(r["pat"]) >= 16 and r["slot"] >= 1]; va = va[:: max(len(va) // 600, 1)]
for r in va: r["code"] = bars.style_code(r["pat"], r["slot"], st, P)
odd = sum(1 << (3 * k) for k in range(1, 16, 2))
def stats(r, pat):
    p = np.maximum(np.asarray(pat, np.int64), 0); n = max(bars.pop(p).sum(), 1); d = bars.describe(pat, 48)
    bits = ((p[:, None] >> (3 * np.arange(16))) & 1).astype(bool).ravel(); best = cur = 0
    for b in np.r_[bits, False]:
        cur = cur + 1 if b else 0; best = max(best, cur)
    lo = (r["below"][:, :P] > 0.5); low = (lo.astype(np.int64) << np.arange(P)).sum(1); has = r["below"][:, P].any()
    kept = bars.pop(p & low).sum() / max(bars.pop(low).sum(), 1) if has else np.nan
    return [100 * bars.pop(p & odd).sum() / n, d[8], d[1], best, d[11], d[5], 100 * kept]
names = ["16th notes %", "4 favourites %", "different/100", "longest 16th run", "triplet/swung %", "steps per bar", "easier chart's steps kept %"]
slot = np.array([r["slot"] for r in va])
def table(label, G):
    D = np.array([stats(r, g) for r, g in zip(va, G)])
    for k, nm in ((1, "Easy"), (2, "Medium"), (3, "Hard"), (4, "Challenge")):
        print(f"  {label:30s} {nm:9s} " + " | ".join(f"{np.nanmean(D[slot == k, j]):5.1f} ({np.nanmedian(D[slot == k, j]):5.1f})" for j in range(len(names))), flush=True)
print(f"{len(va)} validation charts; mean (median). Model {sys.argv[1]}, step {ck['step']}")
print(f"  {'':40s} " + " | ".join(f"{n[:13]:>13s}" for n in names))
table("human charts", [r["pat"] for r in va])
table("model, shown the easier chart", bars.write_rhythms(model, ck, va, dev, seed=1))
table("model, not shown it", bars.write_rhythms(model, ck, [dict(r, below=np.zeros_like(r["below"])) for r in va], dev, seed=1))
