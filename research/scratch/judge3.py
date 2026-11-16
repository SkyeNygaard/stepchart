"""A second yardstick: a judge trained to tell intact human charts from human charts damaged on purpose (bars shuffled, looped, steps
dropped, arrows scrambled, bursts added) - so it knows what damage looks like rather than what our generator looks like - then asked about
generated charts. python judge2.py <features npz from stress.py> <endtoend tag> [tag ...]   CPU."""
import sys, json, numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
z = np.load(sys.argv[1], allow_pickle=True); keys = [str(k) for k in z["keys"]]; ids = z["ids"]
names = [k for k in z.files if k not in ("keys", "ids")]; bad = [k for k in names if k != "untouched"]
songs = sorted(set(ids)); fold = dict(zip(songs, np.random.default_rng(1).integers(0, 5, len(songs)))); f = np.array([fold[i] for i in ids])
X = np.concatenate([z["untouched"]] + [z[k] for k in bad]); y = np.r_[np.zeros(len(ids)), np.ones(len(ids) * len(bad))]; ff = np.tile(f, 1 + len(bad))
models = [HistGradientBoostingClassifier(max_iter=200, learning_rate=0.06, max_leaf_nodes=8, l2_regularization=1.0, class_weight="balanced", random_state=0).fit(X[ff != k], y[ff != k]) for k in range(5)]
score = lambda F, fo: np.concatenate([models[k].predict_proba(F[fo == k])[:, 1] for k in range(5)])
ph = score(z["untouched"], f); print(f"damage judge, on songs it was not fitted on. Verdict 'damaged' (0..1): intact human charts {ph.mean():.2f}")
for k in bad: print(f"   {k.replace('_', ' '):52s} {score(z[k], f).mean():.2f}   told from intact human charts {roc_auc_score(np.r_[np.zeros(len(ph)), np.ones(len(ph))], np.r_[ph, score(z[k], f)]):.2f} (0.5 = not at all, 1 = always)")
h = z["untouched"]; print("human charts, the three measures that hear the song (average):", {k: round(float(np.nanmean(h[:, i])), 2) for i, k in enumerate(keys) if "sound start" in k or "intensity" in k or "per 10 s" in k})
for tag in sys.argv[2:]:
    rows = [r for r in json.load(open(f"runs/endtoend_test_{tag}.json"))["charts"] if r.get("critic")]
    G = np.array([[r["critic"]["gen"].get(k, np.nan) for k in keys] + [r["slot"]] for r in rows], float); H = np.array([[r["critic"]["human"].get(k, np.nan) for k in keys] + [r["slot"]] for r in rows], float)
    fo = np.array([fold.get(r["id"], 0) for r in rows]); pg, p0 = score(G, fo), score(H, fo); slot = np.array([r["slot"] for r in rows])
    print(f"{tag:10s} generated charts look damaged: {pg.mean():.2f} (human charts of the same songs {p0.mean():.2f}); told from human {roc_auc_score(np.r_[np.zeros(len(p0)), np.ones(len(pg))], np.r_[p0, pg]):.3f} | "
          f"Beginner-Medium {pg[slot < 3].mean():.2f} vs {p0[slot < 3].mean():.2f}, Hard-Challenge {pg[slot >= 3].mean():.2f} vs {p0[slot >= 3].mean():.2f}")
