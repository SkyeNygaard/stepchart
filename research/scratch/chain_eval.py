"""Rhythm models alone, as the generator chains them (each level built on the model's own easier chart, generator
settings), on the same validation charts: python chain_eval.py <dev> <model> [model ...] [critic=<rhythm critic>]
Per model: the hand-measure rhythm judge (0.5 = cannot tell from human), agreement with the human rhythm, how the
charts are put together, and (if a critic is named) how often it ranks the human chart above the model's.
"b5:human" = b5 shown the HUMAN easier chart at every level, as in its training (what does seeing its own cost?)."""
import sys, pickle, numpy as np, torch
sys.path.insert(0, "src")
import bars, critic, halfbar
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold
dev = torch.device(sys.argv[1]); names = [a for a in sys.argv[2:] if "=" not in a]; cname = dict(a.split("=") for a in sys.argv[2:] if "=" in a).get("critic")
rows = pickle.load(open("data/bars48/val.pkl", "rb")); ok = lambda r: np.mean(np.asarray(r["pat"]) >= 0) > 0.9 and len(r["pat"]) >= 16
songs = sorted({r["song"] for r in rows}); good = [s for s in songs if all(ok(r) for r in rows if r["song"] == s)]; keep = set(good[1::2][:110])     # the other half of the songs from rerank.py's
A = pickle.load(open(critic.DATA / "val_arc.pkl", "rb")); F4 = [critic.feats4(r["feats"], A[i]) for i, r in enumerate(rows) if r["song"] in keep]
R = [r for r in rows if r["song"] in keep]; n = len(R); human = [np.asarray(r["pat"]) for r in R]; slot = np.array([r["slot"] for r in R]); song = np.array([r["song"] for r in R]); hard = slot >= 3
Dh = np.array([halfbar.describe48(h, 48) for h in human]); six = sum(1 << (3 * k) for k in range(16)); odd = sum(1 << (3 * k) for k in range(1, 16, 2))
share = lambda P_, mask, m: 100 * sum(bars.pop(np.maximum(p, 0) & mask).sum() for p, k in zip(P_, m) if k) / max(sum(bars.pop(np.maximum(p, 0)).sum() for p, k in zip(P_, m) if k), 1)
grid = lambda pat: np.concatenate([((np.maximum(pat, 0)[:, None] >> np.arange(48)) & 1).astype(np.uint8)[..., None], np.zeros((len(pat), 48, 3), np.uint8)], -1)
cm = critic.load_model(cname, "cpu") if cname else None; sc = lambda P_: critic.score(*cm, [(grid(p), f, r["b0"], r["meter"], r["slot"]) for p, f, r in zip(P_, F4, R)], "cpu")
print(f"{n} validation charts of {len(keep)} songs. human: steps per bar {Dh[:, 5].mean():.2f} | favourites {Dh[:, 8].mean():.1f}%, hard {Dh[hard, 8].mean():.1f}% | different rhythms per 100 bars {Dh[:, 1].mean():.1f} | bar same as before {Dh[:, 0].mean():.3f} | hard: 16ths {share(human, odd, hard):.1f}% | triplet or swung steps {share(human, ~six, np.ones(n, bool)):.2f}%")
lower = {}                                                      # each chart's next easier chart of the same song
for s_ in keep:
    js = sorted([j for j, r in enumerate(R) if r["song"] == s_], key=lambda j: R[j]["meter"])
    for a_, b_ in zip(js[:-1], js[1:]): lower[b_] = a_
def kept(P_):                                                   # share of the easier chart's steps that are also in the harder chart
    num = den = 0
    for j, i in lower.items():
        lo = (bars.below_feats(np.maximum(P_[i], 0), R[i]["b0"], 0, len(P_[j]), R[j]["b0"], 48)[:, :48] > 0); hi = ((np.maximum(P_[j], 0)[:, None] >> np.arange(48)) & 1).astype(bool)
        num += int((lo & hi).sum()); den += int(lo.sum())
    return num / max(den, 1)
print(f"  human chart sets keep {kept(human):.1%} of the easier chart's steps in the next harder one")
sh = sc(human) if cm else None
for name in names:
    G = critic.write_chain(name.split(":")[0], R, dev, human_below=name.endswith(":human")); Dg = np.array([halfbar.describe48(g, 48) for g in G])
    X = np.concatenate([np.column_stack([Dh, slot]), np.column_stack([Dg, slot])]); y = np.r_[np.zeros(n), np.ones(n)]; p = np.zeros(2 * n)
    for a, b in GroupKFold(5).split(X, y, np.r_[song, song]):
        p[b] = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06, max_leaf_nodes=8, l2_regularization=1.0, random_state=0).fit(X[a], y[a]).predict_proba(X[b])[:, 1]
    agree = np.mean([2 * bars.pop(h[h >= 0] & g[h >= 0]).sum() / max(bars.pop(h[h >= 0]).sum() + bars.pop(g[h >= 0]).sum(), 1) for h, g in zip(human, G)])
    print(f"  {name:10s} judge {roc_auc_score(y, p):.3f} | agree {agree:.3f} | steps per bar {Dg[:, 5].mean():.2f} | favourites {Dg[:, 8].mean():.1f}%, hard {Dg[hard, 8].mean():.1f}% | different rhythms per 100 bars {Dg[:, 1].mean():.1f} | bar same as before {Dg[:, 0].mean():.3f} | hard: 16ths {share(G, odd, hard):.1f}% | triplet or swung steps {share(G, ~six, np.ones(n, bool)):.2f}% | easier steps kept {kept(G):.1%}"
          + (f" | critic {cname} ranks the human chart above it {np.mean(sh[:, None] > sc(G)[None]):.3f}" if cm else ""), flush=True)
