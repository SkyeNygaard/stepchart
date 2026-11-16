"""Why is the bar model less square inside the generator than alone? Compare what it is shown in both settings, same song and chart."""
import sys, json, pickle, pathlib, numpy as np, torch
sys.path.insert(0, "src")
import bars, generate
from generate import make, load_placer
from arrows import load_model as load_arrows
meta = dict(json.load(open("runs/meta.json")), ddr_intro=True, bars="b3", vocal_led=False, dynamics=0, bars_dial="none", pack="own")
dev = torch.device("mps"); models = (load_placer(meta["placer"], dev)[0], load_arrows(meta["arrows"], dev))
S_ = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}; VA = pickle.load(open(f"{bars.DATA}/val.pkl", "rb"))
seen = []; orig = bars.rhythm_steps
def spy(charts, vocab, temp=1.0, bonus=None, seed=0):
    out = yield from orig(charts, vocab, temp, bonus, seed); seen.append((charts[0], out[0])); return out
bars.rhythm_steps = spy
sig = lambda x: 1 / (1 + np.exp(-x.astype(np.float32)))
pos = lambda f: (sig(f[:, 0::12, 0]).mean(), sig(f[:, 6::12, 0]).mean(), sig(f[:, 3::6, 0]).mean(), f[:, 0::12, 2].mean(), f[:, 6::12, 2].mean())
share = lambda pat: (lambda p: (bars.pop(p & sum(1 << (12 * k) for k in range(4))).sum() / max(bars.pop(p).sum(), 1), bars.pop(p).mean()))(np.maximum(np.asarray(pat, np.int64), 0))
for sid in sys.argv[1:]:
    s = S_[sid]; seen.clear(); want = sorted({c["meter"] for c in s["charts"] if c["slot"] < 5 and 1 <= c["meter"] <= 19})
    make(s["audio"], title=sid, out="/tmp/dial_out", style=s["style"], meta=dict(meta, pack=s["pack"]), models=models, dev=dev, levels=want, honest=False)
    print(sid, "levels", want)
    for c, pat in seen:
        r = next((r for r in VA if r["song"] == sid and r["meter"] == c["meter"]), None)
        if r is None: continue
        a, b = pos(c["feats"]), pos(r["feats"]); q, n = share(pat); hq, hn = share(r["pat"])
        print(f"   slot {c['slot']} level {c['meter']:2d}: generator - timing model's chance on quarter / 8th / 16th lines {a[0]:.2f} {a[1]:.2f} {a[2]:.2f}, heard on quarter / 8th {a[3]:.2f} {a[4]:.2f}, {len(c['feats'])} bars from bar {c['b0']} -> writes {q:.0%} quarters, {n:.1f} steps a bar"
              f" | prepared (human bar lines) - {b[0]:.2f} {b[1]:.2f} {b[2]:.2f}, heard {b[3]:.2f} {b[4]:.2f}, {len(r['feats'])} bars from bar {r['b0']}; human chart {hq:.0%} quarters, {hn:.1f} steps a bar")
