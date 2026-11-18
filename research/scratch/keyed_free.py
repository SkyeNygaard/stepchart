"""Which of the detector's 12 chart measures give a network's charts away? (NOTEBOOK 11-17, after f6.) The standard
harness (fill2.py <net> write, CODE=level GUIDE=1, 382 validation charts, two seeds) is run once with the measures of
every chart kept; then the detector (as fill.evaluate: gradient boosting on the 12 measures + difficulty, 5 folds by
song) is retrained with each measure left out of both sides, and with each measure alone. A measure whose removal
brings the detector towards 0.5 is a giveaway; "alone" says how much it gives away by itself.
  env CODE=level GUIDE=1 python research/scratch/keyed_free.py f5"""
import sys, os, pickle
sys.path[:0] = ["src", "research/scratch"]
NAME = sys.argv[1]; sys.argv = ["fill2.py", NAME, "write", "seeds=2"]
import numpy as np
import fill2, fill, halfbar, bars
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold

out = f"runs/keyed_free_{NAME}.pkl"
if not os.path.exists(out):
    seen, orig = [], halfbar.describe48
    halfbar.describe48 = lambda pat, P: seen.append(orig(pat, P)) or seen[-1]
    fill.decode = fill2.decode; fill.evaluate(NAME, ["write"], 120, 2, "val")
    rows = pickle.load(open(f"{fill.DATA}/val.pkl", "rb"))                      # the same charts as fill.evaluate picks
    ok = lambda r: np.mean(np.asarray(r["pat"]) >= 0) > 0.9 and len(r["pat"]) >= 32
    songs = sorted({r["song"] for r in rows}); good = [s for s in songs if all(ok(r) for r in rows if r["song"] == s)]; keep = good[::max(1, len(good) // 120)][:120]
    R = [r for r in rows if r["song"] in set(keep)]; n = len(R); D = np.array(seen)        # (the style tables call it too: the written charts are the last 2n, one seed after the other)
    Dh = np.array([orig(halfbar.whole(np.asarray(r["pat"])), 48) for r in R]); print(f"human steps per bar {Dh[:, 5].mean():.2f}, favourites {Dh[:, 8].mean():.1f}% (as fill.evaluate prints)")
    pickle.dump(dict(human=Dh, written=[D[-2 * n:-n], D[-n:]], slot=np.array([r["slot"] for r in R]), group=np.array([r["song"] for r in R])), open(out, "wb"))
K = pickle.load(open(out, "rb")); Dh, slot, group = K["human"], K["slot"], K["group"]; n = len(Dh)


def judge(Dg, cols):
    X = np.concatenate([np.column_stack([Dh[:, cols], slot]), np.column_stack([Dg[:, cols], slot])]); y = np.r_[np.zeros(n), np.ones(n)]; p = np.zeros(2 * n)
    for a, b in GroupKFold(5).split(X, y, np.r_[group, group]):
        p[b] = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06, max_leaf_nodes=8, l2_regularization=1.0, random_state=0).fit(X[a], y[a]).predict_proba(X[b])[:, 1]
    return roc_auc_score(y, p)


J = lambda cols: np.mean([judge(Dg, cols) for Dg in K["written"]])
every = list(range(12)); full = J(every); hard = slot >= 3
print(f"{NAME}: {n} charts, two seeds. Detector on all 12 measures {full:.3f} (0.5 = cannot tell); difficulty alone {J([]):.3f}")
print(f"  {'measure':62s} {'left out':>8s} {'alone':>6s} | human -> written, all / Hard and Challenge")
out_ = {k: J([c for c in every if c != k]) for k in every}; w = np.mean(K["written"], 0)
for k in sorted(every, key=out_.get):
    print(f"  {bars.NAMES[k]:62s} {out_[k]:8.3f} {J([k]):6.3f} | {Dh[:, k].mean():6.2f} -> {w[:, k].mean():6.2f} / {Dh[hard, k].mean():6.2f} -> {w[hard, k].mean():6.2f}", flush=True)
