"""Trim the unlikely tail when drawing bar rhythms, and draw hotter to compensate: the bar model alone on validation charts
(human bar lines, building on its own easier charts as in the generator). Rhythm-only judge, variety, favourites. Runs on the CPU."""
import sys, pickle, numpy as np, torch
sys.path.insert(0, "src")
import bars
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold
dev = torch.device("cpu"); torch.set_num_threads(4); model, ck = bars.load_model("b3", dev); st, P = ck["styles"], ck["P"]
rows = [r for r in pickle.load(open(f"{bars.DATA}/val.pkl", "rb")) if np.mean(r["pat"] >= 0) > 0.9 and len(r["pat"]) >= 16]; bars.link(rows, P)
songs = {}
for r in rows: songs.setdefault(r["song"], []).append(r)
keep = sorted(songs)[::2][:110]; va = [r for s in keep for r in sorted(songs[s], key=lambda r: r["meter"])]; rng = np.random.default_rng(0)
for s in keep:
    code = int(rng.choice(bars.NSTYLE, p=st["share"])) + 1
    for r in songs[s]: r["code"] = code
human = [r["pat"] for r in va]; slot = np.array([r["slot"] for r in va]); group = np.array([r["song"] for r in va]); Dh = np.array([bars.describe(h, 48) for h in human]); hard = slot >= 3
def judge(Dg):
    X = np.concatenate([np.column_stack([Dh, slot]), np.column_stack([Dg, slot])]); y = np.r_[np.zeros(len(Dh)), np.ones(len(Dg))]; g2 = np.r_[group, group]; p = np.zeros(len(y))
    for a, b in GroupKFold(5).split(X, y, g2):
        p[b] = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06, max_leaf_nodes=8, l2_regularization=1.0, random_state=0).fit(X[a], y[a]).predict_proba(X[b])[:, 1]
    return roc_auc_score(y, p)
def chain(temp, top_p):
    out = {}; todo = {s: sorted(songs[s], key=lambda r: r["meter"]) for s in keep}
    for depth in range(5):
        batch = [(s, todo[s][depth]) for s in keep if len(todo[s]) > depth]
        if not batch: break
        charts = []
        for s, r in batch:
            prev = todo[s][depth - 1] if depth else None
            below = np.zeros_like(r["below"]) if prev is None else bars.below_feats(out[id(prev)], prev["b0"], prev["meter"], len(r["pat"]), r["b0"], P)
            charts.append(dict(r, below=below, top_p=top_p, guide=1.5))
        for (s, r), g in zip(batch, bars.write_rhythms(model, ck, charts, dev, temp=temp, seed=1)): out[id(r)] = g
    return [out[id(r)] for r in va]
print(f"{len(va)} validation charts of {len(keep)} songs; the generator's style strength (1.5). Human: favourites all {Dh[:, 8].mean():.1f}%, hard {Dh[hard, 8].mean():.1f}%; different rhythms per 100 bars {Dh[:, 1].mean():.1f}, hard {Dh[hard, 1].mean():.1f}; bar same as the one before {Dh[:, 0].mean():.3f}", flush=True)
for temp, tp in ((1.0, 1.0), (1.0, 0.9), (1.1, 0.9), (1.15, 0.85), (1.2, 0.8), (1.3, 0.7)):
    G = chain(temp, tp); D = np.array([bars.describe(g, 48) for g in G]); agree = np.mean([2 * bars.pop(h[h >= 0] & g[h >= 0]).sum() / max(bars.pop(h[h >= 0]).sum() + bars.pop(g[h >= 0]).sum(), 1) for h, g in zip(human, G)])
    print(f"  draw {temp}, keep the likeliest {tp:.0%}: judge {judge(D):.3f} | agree {agree:.3f} | favourites {D[:, 8].mean():.1f}%, hard {D[hard, 8].mean():.1f}% | different per 100 bars {D[:, 1].mean():.1f}, hard {D[hard, 1].mean():.1f} | bar same as before {D[:, 0].mean():.3f} | steps per bar {D[:, 5].mean():.2f}", flush=True)
