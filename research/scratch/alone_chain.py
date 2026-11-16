"""The linked bar model alone on human bar lines: note values when it is shown the HUMAN easier chart, when it is shown nothing, and when it
is shown its OWN easier chart (as in the generator). python alone_chain.py <model>"""
import sys, pickle, numpy as np, torch
sys.path.insert(0, "src")
import bars
dev = torch.device("mps"); model, ck = bars.load_model(sys.argv[1], dev); st, P = ck["styles"], ck["P"]
rows = [r for r in pickle.load(open(f"{bars.DATA}/val.pkl", "rb")) if np.mean(r["pat"] >= 0) > 0.9 and len(r["pat"]) >= 16]; bars.link(rows, P)
songs = {}
for r in rows: songs.setdefault(r["song"], []).append(r)
keep = sorted(songs)[::2][:150]; va = [r for s in keep for r in sorted(songs[s], key=lambda r: r["meter"])]
rng = np.random.default_rng(0)
for s in keep:
    code = int(rng.choice(bars.NSTYLE, p=st["share"])) + 1
    for r in songs[s]: r["code"] = code
q4 = sum(1 << (12 * k) for k in range(4)); e8 = sum(1 << (12 * k + 6) for k in range(4)); odd = sum(1 << (3 * k) for k in range(1, 16, 2))
def stats(pat):
    p = np.maximum(np.asarray(pat, np.int64), 0); n = max(bars.pop(p).sum(), 1); d = bars.describe(pat, 48)
    return [100 * bars.pop(p & q4).sum() / n, 100 * bars.pop(p & e8).sum() / n, 100 * bars.pop(p & odd).sum() / n, d[8], d[1], d[5]]
names = ["quarter notes %", "8th notes %", "16th notes %", "4 favourites %", "different/100", "steps per bar"]; slot = np.array([r["slot"] for r in va])
def table(label, G):
    D = np.array([stats(g) for g in G])
    for k, nm in ((1, "Easy"), (2, "Medium"), (3, "Hard"), (4, "Challenge")):
        print(f"  {label:34s} {nm:9s} " + " | ".join(f"{D[slot == k, j].mean():5.1f} ({np.median(D[slot == k, j]):5.1f})" for j in range(len(names))), flush=True)
print(f"{len(va)} validation charts of {len(keep)} songs; mean (median)"); print(f"  {'':44s} " + " | ".join(f"{n[:13]:>13s}" for n in names))
table("human charts", [r["pat"] for r in va])
table("model, shown the human easier chart", bars.write_rhythms(model, ck, va, dev, seed=1))
table("model, shown nothing", bars.write_rhythms(model, ck, [dict(r, below=np.zeros_like(r["below"])) for r in va], dev, seed=1))
# its own chain: easiest first, each next chart of the song shown what the model wrote for the one before
out = {}; todo = {s: sorted(songs[s], key=lambda r: r["meter"]) for s in keep}
for depth in range(5):
    batch = [(s, todo[s][depth]) for s in keep if len(todo[s]) > depth and (depth == 0 or todo[s][depth]["meter"] > todo[s][depth - 1]["meter"])]
    if not batch: break
    charts = []
    for s, r in batch:
        prev = todo[s][depth - 1] if depth else None
        below = np.zeros_like(r["below"]) if prev is None or id(prev) not in out else bars.below_feats(out[id(prev)], prev["b0"], prev["meter"], len(r["pat"]), r["b0"], P)
        charts.append(dict(r, below=below))
    for (s, r), g in zip(batch, bars.write_rhythms(model, ck, charts, dev, seed=1)): out[id(r)] = g
m = np.array([id(r) in out for r in va]); va2 = [r for r in va if id(r) in out]; slot = slot[m]
table("model, shown its own easier chart", [out[id(r)] for r in va2])
