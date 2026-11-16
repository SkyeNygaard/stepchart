"""python judge_cmp.py <split> <tag> [tag ...]: judge (all measures / rhythm only), agreement, and the key measures for whole-pipeline runs."""
import json, sys, numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
def score(rows, seed, only=None):
    keys = sorted(k for k in rows[0]["critic"]["human"] if "bars per chart" not in k and "in between" not in k and (only is None or only(k)))
    X = np.array([[r["critic"][w].get(k, np.nan) for k in keys] + [r["slot"]] for r in rows for w in ("human", "gen")], float)
    y = np.array([w == "gen" for r in rows for w in ("human", "gen")]); songs = sorted({r["id"] for r in rows})
    rng = np.random.default_rng(seed); fold = dict(zip(songs, rng.integers(0, 5, len(songs)))); f = np.array([fold[r["id"]] for r in rows for _ in range(2)]); p = np.zeros(len(y))
    for k in range(5):
        p[f == k] = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06, max_leaf_nodes=8, l2_regularization=1.0, random_state=seed).fit(X[f != k], y[f != k]).predict_proba(X[f == k])[:, 1]
    return roc_auc_score(y, p)
arrowish = lambda k: any(w in k for w in ("arrows", "double", "crossed", "twisted", "same-panel", "jump", "foot", "holds", "back-and-forth", "four different"))
show = [("change bar to bar", "steps per bar: change from one bar to the next (mean, steps)"), ("same count as bar before %", "bars with exactly as many steps as the bar before, %"),
        ("next bar alike", "steps per bar: how alike a bar is to the next bar (-1..1)"), ("different rhythms /100 bars", "different bar rhythms per 100 bars"),
        ("bars repeating a rhythm", "bars that repeat an earlier bar's rhythm"), ("longest 8th run", "longest run of 8ths or faster, steps"), ("16th notes %", "on 16th notes, %"),
        ("crossed legs /100", "crossed-leg steps per 100"), ("jumps in fast runs %", "jumps squeezed into fast runs, % of jumps")]
split = sys.argv[1]; first = True
for tag in sys.argv[2:]:
    rows = json.load(open(f"~/Programming/ddr-chart-gen/runs/endtoend_{split}_{tag}.json"))["charts"]
    m = lambda w, k: np.nanmean([r["critic"][w].get(k, np.nan) for r in rows])
    if first:
        print(f"{'human charts':14s} judge   -    rhythm-only   -    agreement   -   | " + "; ".join(f"{n} {m('human', k):.2f}" for n, k in show)); first = False
    v = [score(rows, s) for s in range(6)]; vr = [score(rows, s, lambda k: not arrowish(k)) for s in range(3)]
    print(f"{tag:14s} judge {np.mean(v):.3f} rhythm-only {np.mean(vr):.3f} agreement {np.mean([r['f20'] for r in rows]):.3f} | " + "; ".join(f"{n} {m('gen', k):.2f}" for n, k in show), flush=True)
