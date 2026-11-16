"""Idea 32: predict from the song whether a human charter's tempo is the tracked one, twice it, or half - against the
rules "never change" and "double below N BPM". 5-fold by song; the test split is never used to fit."""
import sys, collections, numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
d = np.load(sys.argv[0].replace("tempo_fit.py", "tempo_feat.npz")); X, ids = d["X"], d["ids"]; style, split = ids[:, 1], ids[:, 2]
ratio = X[:, 1] / X[:, 0]; y = np.where(np.abs(ratio - 2) < 0.12, 1, np.where(np.abs(ratio - 0.5) < 0.03, -1, np.where(np.abs(ratio - 1) < 0.06, 0, 9)))
print(len(y), "steady songs; human tempo against tracked:", {k: int(v) for k, v in sorted(collections.Counter(y.tolist()).items())}, "(1 = human is double, -1 half, 9 = neither: dropped)")
ok = y != 9; X, y, style, split, ids = X[ok], y[ok], style[ok], split[ok], ids[ok]; bpm = X[:, 0]
for st in sorted(set(style)): m = style == st; print(f"  {st:10s} {m.sum():5d} songs: human double {np.mean(y[m] == 1):.3f}, half {np.mean(y[m] == -1):.3f} | tracked BPM of the doubles: {np.percentile(bpm[m & (y == 1)], [10, 50, 90]).round(0) if (m & (y == 1)).sum() > 3 else '-'}")
F = np.c_[X[:, 0], X[:, 2:15]]                                # tracked BPM, sound starts per beat, the three pulse profiles (not the human chart's own density, not the style)
rng = np.random.default_rng(0); fold = rng.integers(0, 5, len(y)); p = np.zeros(len(y), int); tr = split != "test"
for k in range(5):
    p[fold == k] = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.06, max_leaf_nodes=8, l2_regularization=1.0, random_state=0).fit(F[(fold != k) & tr], y[(fold != k) & tr]).predict(F[fold == k])
rules = {"never change (as now above 80 BPM)": np.zeros(len(y), int), "double below 80 (as now)": (bpm < 80).astype(int), "double below 100": (bpm < 100).astype(int), "double below 110": (bpm < 110).astype(int), "learned from the pulse": p}
for part, m in (("all", np.ones(len(y), bool)), ("official arcade style", style == "ddr_ac"), ("every other style", style != "ddr_ac"), ("test split", split == "test"), ("tracked under 110 BPM", bpm < 110)):
    print(f"{part} ({m.sum()} songs, {np.mean(y[m] != 0):.3f} need a change):")
    for nm, q in rules.items():
        print(f"    {nm:36s} right {np.mean(q[m] == y[m]):.3f} | wrongly changed {np.mean((q[m] != 0) & (y[m] == 0)):.3f} | change missed {np.mean((q[m] == 0) & (y[m] != 0)):.3f}")
g = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.06, max_leaf_nodes=8, l2_regularization=1.0, random_state=0).fit(F[tr], y[tr])
from sklearn.inspection import permutation_importance
names = ["tracked BPM", "sound starts per beat"] + [f"{b} {w}" for b in ("all", "low", "high") for w in ("on beats", "on 8ths", "on 16ths", "on 32nds")]
imp = permutation_importance(g, F[tr][:1500], y[tr][:1500], n_repeats=3, random_state=0).importances_mean
print("what it uses most:", ", ".join(f"{names[i]} {imp[i]:.3f}" for i in np.argsort(-imp)[:6]))
