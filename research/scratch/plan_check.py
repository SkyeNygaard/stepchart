"""Could a learned 'density plan' beat the hand-made dynamics rule? Human validation charts, 4-bar sections: how much of a
section's density (relative to its chart's average) can be predicted from (a) what the timing model expects there, (b) how
loud the mix and each separated part are, (c) where in the song the section lies, (d) whether its sound was heard before.
Boosted trees, scored on songs they were not fitted on (share of the variation explained; 0 = nothing, 1 = all). CPU."""
import sys, pickle, pathlib, numpy as np
sys.path.insert(0, "src")
import bars
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold
S = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
va = [r for r in pickle.load(open(f"{bars.DATA}/val.pkl", "rb")) if np.mean(r["pat"] >= 0) > 0.9 and len(r["pat"]) >= 32]
X, y, g, sl = [], [], [], []
for r in va:
    s = S[r["song"]]; c = next((c for c in s["charts"] if c["slot"] == r["slot"]), None); f = pathlib.Path(f"data/hear/stems/{s['id']}.npy")
    if c is None or not f.exists(): continue
    mel = np.load(f"data/feat/{s['id']}.npy", mmap_mode="r"); st = np.load(f, mmap_mode="r"); T = min(len(mel), len(st)); n = len(r["pat"])
    gb = 4 * r["b0"] + np.arange(n + 1) * 4.0; spb = 60 / c["bpm_max"]; rb, rt = c["beat"], c["t"]
    t = np.interp(gb, rb, rt); t = np.where(gb < rb[0], rt[0] - (rb[0] - gb) * spb, np.where(gb > rb[-1], rt[-1] + (gb - rb[-1]) * spb, t))
    fr = np.clip(np.round(t * 100).astype(int) + s["lag"], 0, T - 1); k = n // 4
    if k < 8: continue
    cut = fr[::4][:k + 1]; mean = lambda x: np.array([float(np.asarray(x[a:b], np.float32).mean()) if b > a else np.nan for a, b in zip(cut[:-1], cut[1:])])
    loud = [mean(np.asarray(mel[:T], np.float32).mean(1))] + [mean(st[:T, 22 * j + 20]) for j in range(4)]
    if any(np.isnan(v).any() or v.std() == 0 for v in loud): continue
    z = lambda v: (v - v.mean()) / v.std()
    H = bars.pop(np.maximum(r["pat"], 0))[:4 * k].reshape(k, 4).sum(1).astype(float); E = (1 / (1 + np.exp(-r["feats"][:4 * k, ::3, 0].astype(np.float32)))).sum(1).reshape(k, 4).sum(1)
    if H.mean() == 0 or E.mean() == 0: continue
    tw = r.get("twin"); 
    if tw is None: tw, _ = bars.twin_bars(r["feats"])
    heard = (np.asarray(tw[:4 * k]) >= 0).reshape(k, 4).mean(1)                      # share of the section's bars that sound like an earlier bar
    for i in range(k):
        X.append([E[i] / E.mean(), i / k, (k - i) * 4, i * 4, heard[i]] + [z(v)[i] for v in loud] + [r["slot"], r["meter"]]); y.append(H[i] / H.mean()); g.append(r["song"]); sl.append(r["slot"])
X, y, g = np.array(X, np.float32), np.array(y), np.array(g)
cols = {"what the timing model expects": [0], "where in the song (share, bars from start and end)": [1, 2, 3], "loudness of the mix": [5], "loudness of each separated part": [6, 7, 8, 9], "sounds like an earlier section": [4]}
def r2(idx):
    p = np.zeros(len(y))
    for a, b in GroupKFold(5).split(X, y, g):
        p[b] = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.06, max_leaf_nodes=16, l2_regularization=1.0, random_state=0).fit(X[a][:, idx], y[a]).predict(X[b][:, idx])
    return 1 - ((y - p) ** 2).sum() / ((y - y.mean()) ** 2).sum()
print(f"{len(set(g))} songs, {len(y)} sections of 4 bars. Spread of a section's density around its chart's average: {y.std():.2f}")
base = cols["what the timing model expects"] + [10, 11]
print(f"  the timing model's expectation alone: {r2(base):.3f}")
for name, c in cols.items():
    if name != "what the timing model expects": print(f"  + {name}: {r2(base + c):.3f}     (that alone, without the model: {r2(c + [10, 11]):.3f})")
print(f"  + everything: {r2(base + [1, 2, 3, 4, 5, 6, 7, 8, 9]):.3f}")
