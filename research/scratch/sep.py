"""What still tells our charts from human ones? Per difficulty group, each critic measure alone: how well it separates (0.5 = not at all), human mean, ours.
python sep.py runs/endtoend_test_t_bundle.json"""
import json, sys, numpy as np
from sklearn.metrics import roc_auc_score
rows = [r for r in json.load(open(sys.argv[1]))["charts"] if r.get("critic")]
keys = sorted(k for k in rows[0]["critic"]["human"] if "bars per chart" not in k)
print(len(rows), "charts,", len({r["id"] for r in rows}), "songs; overlap", round(float(np.mean([r["f20"] for r in rows])), 3))
for grp, sl in (("Beginner-Easy", (0, 1)), ("Medium", (2,)), ("Hard-Challenge", (3, 4))):
    R = [r for r in rows if r["slot"] in sl]; out = []
    for k in keys:
        h = np.array([r["critic"]["human"].get(k, np.nan) for r in R], float); o = np.array([r["critic"]["gen"].get(k, np.nan) for r in R], float)
        x = np.r_[h, o]; y = np.r_[np.zeros(len(h)), np.ones(len(o))]; ok = ~np.isnan(x)
        if ok.sum() < 20: continue
        a = roc_auc_score(y[ok], x[ok]); out.append((abs(a - 0.5) + 0.5, k, np.nanmean(h), np.nanmean(o), np.nanmedian(h), np.nanmedian(o)))
    print(f"\n{grp} ({len(R)} charts)   steps written per human step: {np.median([r['n_gen'] / max(r['n_human'], 1) for r in R]):.2f}")
    for a, k, h, o, hm, om in sorted(out, reverse=True)[:16]:
        print(f"  {a:.2f}  {k[:62]:62s} human {h:7.2f} (median {hm:6.2f})   ours {o:7.2f} ({om:6.2f})")
