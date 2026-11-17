"""Are our level numbers consistent? (Skye, 11-16: "a 13 varies from impossible to not that hard".) Per chart: steps per second
(first to last step), most steps in any 8 s, longest run of steps under 0.17 s apart, share of 16th notes, share of rows
that are jumps. (1) Per level, human arcade test charts against ours: typical value and the 10-90% spread. (2) A difficulty
estimator (gradient-boosted trees on those five numbers) trained on human arcade TRAINING charts, then: how far human test
charts' levels are from its estimate, and how far ours are - if ours are much further, our labels are the inconsistent part.
  python research/scratch/level_spread.py tag [tag ...]      (runs/eval_<tag>_test)"""
import sys, pickle, pathlib, numpy as np
sys.path.insert(0, "src")
from place import usable
from preview import chart_json
from sklearn.ensemble import HistGradientBoostingRegressor

def feats(t, n_pan, sixteenth):
    t = np.asarray(t); o = np.argsort(t); t, n_pan, sixteenth = t[o], np.asarray(n_pan)[o], np.asarray(sixteenth)[o]
    if len(t) < 16: return None
    span = max(t[-1] - t[0], 1.0); per8 = np.searchsorted(t, t + 8.0) - np.arange(len(t))
    fast = np.diff(t) < 0.17; run = best = 0
    for f in fast: run = run + 1 if f else 0; best = max(best, run)
    return [len(t) / span, per8.max(), best + 1, sixteenth.mean(), (n_pan >= 2).mean()]

def human_rows(split):
    X, y = [], []
    for s in pickle.load(open("data/index.pkl", "rb")):
        if s["split"] != split or not usable(s) or s["style"] != "ddr_ac": continue
        for c in s["charts"]:
            if c["slot"] > 4: continue
            st = c["is_step"]; code = np.asarray(c["code"])[st]
            pan = sum(((code // 4 ** k) % 4 >= 1) & ((code // 4 ** k) % 4 <= 2) for k in range(4))
            b = np.asarray(c["beat"])[st] * 4; six = np.abs(b - np.round(b)) < 0.01; six &= (np.round(b) % 2 == 1)
            f = feats(np.asarray(c["t"])[st], pan, six)
            if f: X.append(f); y.append(c.get("level", c["meter"]))
    return np.array(X), np.array(y)

Xtr, ytr = human_rows("train"); Xte, yte = human_rows("test")
est = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_leaf_nodes=15, random_state=0).fit(Xtr, ytr)
ours = {}
for tag in sys.argv[1:]:
    X, y = [], []
    for sm in pathlib.Path(f"runs/eval_{tag}_test").glob("*/*.sm"):
        for c in chart_json(sm)["charts"]:
            t = np.array([n[0] for n in c["notes"]]); rows, inv = np.unique(np.round(t, 3), return_inverse=True)
            pan = np.bincount(inv); q = np.array([n[2] for n in c["notes"]]); six = np.zeros(len(rows), bool); six[inv[q == 16]] = True
            f = feats(rows, pan, six)
            if f: X.append(f); y.append(c["meter"])
    ours[tag] = (np.array(X), np.array(y))

names = ["steps/s", "most in 8 s", "longest fast run", "16ths %", "jumps %"]
print(f"human arcade charts: {len(ytr)} training (the estimator), {len(yte)} test")
print("per level, typical (10-90%): human test | ours (all tags pooled)")
Xo = np.concatenate([v[0] for v in ours.values()]); yo = np.concatenate([v[1] for v in ours.values()])
for lv in range(6, 17):
    h, o = Xte[yte == lv], Xo[yo == lv]
    if len(h) < 3 or len(o) < 3: continue
    cell = lambda a, j, k=1: f"{np.median(a[:, j]) * k:5.1f} ({np.percentile(a[:, j], 10) * k:4.1f}-{np.percentile(a[:, j], 90) * k:4.1f})"
    print(f"  level {lv:2d} ({len(h):3d} | {len(o):3d} charts): " + " ; ".join(f"{names[j]} {cell(h, j, 100 if j > 2 else 1)} | {cell(o, j, 100 if j > 2 else 1)}" for j in range(3)))
err = lambda X, y: np.abs(est.predict(X) - y)
print(f"estimator vs the label, typical miss (90% within): human test {np.median(err(Xte, yte)):.2f} ({np.percentile(err(Xte, yte), 90):.2f})")
for tag, (X, y) in ours.items():
    e = err(X, y); d = est.predict(X) - y
    print(f"  ours {tag}: {np.median(e):.2f} ({np.percentile(e, 90):.2f}); our label minus the estimate, typical {np.median(-d):+.2f}, charts 2+ levels too high {100 * np.mean(-d >= 2):.0f}%, 2+ too low {100 * np.mean(d >= 2):.0f}%")
