"""Judge several whole-pipeline runs on exactly the same measures (those every run has): python judge_fair.py <split> <tag> [tag ...]"""
import json, sys, numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
split, tags = sys.argv[1], sys.argv[2:]
R = {t: json.load(open(f"runs/endtoend_{split}_{t}.json"))["charts"] for t in tags}
common = set.intersection(*[set(r[0]["critic"]["human"]) & set(r[0]["critic"]["gen"]) for r in R.values()])
keys = sorted(k for k in common if "bars per chart" not in k and "in between" not in k and "jumps and freezes" not in k)
arrowish = lambda k: any(w in k for w in ("arrows", "double", "crossed", "twisted", "same-panel", "jump", "foot", "holds", "back-and-forth", "four different", "jumps and freezes"))
def score(rows, seed, ks):
    X = np.array([[r["critic"][w].get(k, np.nan) for k in ks] + [r["slot"]] for r in rows for w in ("human", "gen")], float)
    y = np.array([w == "gen" for r in rows for w in ("human", "gen")]); songs = sorted({r["id"] for r in rows})
    rng = np.random.default_rng(seed); fold = dict(zip(songs, rng.integers(0, 5, len(songs)))); f = np.array([fold[r["id"]] for r in rows for _ in range(2)]); p = np.zeros(len(y))
    for k in range(5):
        p[f == k] = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06, max_leaf_nodes=8, l2_regularization=1.0, random_state=seed).fit(X[f != k], y[f != k]).predict_proba(X[f == k])[:, 1]
    return roc_auc_score(y, p)
print(f"{len(keys)} measures shared by all runs")
for t in tags:
    a = [score(R[t], s, keys) for s in range(8)]; r = [score(R[t], s, [k for k in keys if not arrowish(k)]) for s in range(4)]; w = [score(R[t], s, [k for k in keys if arrowish(k)]) for s in range(4)]
    print(f"{t:14s} judge {np.mean(a):.3f} (wobble {np.std(a):.3f}) | rhythm measures only {np.mean(r):.3f} | arrow measures only {np.mean(w):.3f} | overlap {np.mean([x['f20'] for x in R[t]]):.3f}", flush=True)
