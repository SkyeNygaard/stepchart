"""Ranked gaps between our charts and the human chart of the same song, from whole-pipeline test results on disk."""
import json, sys, numpy as np
from sklearn.metrics import roc_auc_score
arrowish = lambda k: any(w in k for w in ("arrows", "double", "crossed", "twisted", "same-panel", "jump", "foot", "holds", "back-and-forth", "four different", "panel", "hold", "facing", "mirror"))
for tag, name in ((sys.argv[1], "BAR MODEL"), (sys.argv[2], "STEP BY STEP")):
    rows = json.load(open(f"runs/endtoend_test_{tag}.json"))["charts"]
    keys = sorted(k for k in rows[0]["critic"]["human"] if "bars per chart" not in k)
    for grp, sl in (("Beginner-Medium", (0, 1, 2)), ("Hard-Challenge", (3, 4))):
        R = [r for r in rows if r["slot"] in sl]; out = []
        for k in keys:
            h = np.array([r["critic"]["human"].get(k, np.nan) for r in R], float); g = np.array([r["critic"]["gen"].get(k, np.nan) for r in R], float)
            ok = ~np.isnan(h) & ~np.isnan(g)
            if ok.sum() < 20 or np.nanstd(h[ok]) == 0: continue
            auc = roc_auc_score(np.r_[np.zeros(ok.sum()), np.ones(ok.sum())], np.r_[h[ok], g[ok]]); auc = max(auc, 1 - auc)
            out.append((auc, (g[ok].mean() - h[ok].mean()) / h[ok].std(), k, h[ok].mean(), g[ok].mean()))
        out.sort(reverse=True)
        print(f"\n{name}, {grp} ({len(R)} charts): single-measure hit rate | gap in human spreads | measure | human | ours")
        for auc, d, k, h, g in out[:14]:
            print(f"  {auc:.2f}  {d:+.2f}  {'A' if arrowish(k) else 'R'}  {k[:66]:66s} {h:8.2f} {g:8.2f}")
