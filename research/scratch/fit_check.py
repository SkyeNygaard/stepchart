"""Which way of fitting the chooser generalises to new songs? Error on left-out songs (3 rounds), with and without history."""
import sys, time, numpy as np
sys.path.insert(0, "src")
import rhythm as R
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import HistGradientBoostingClassifier
charts, S = R.load_charts()
val = [k for k in charts if k[0] == "val"]; songs = sorted({k[1] for k in val}); fold = dict(zip(songs, np.random.default_rng(0).integers(0, 3, len(songs))))
err = lambda z, y: float(np.mean(np.maximum(z, 0) - z * y + np.log1p(np.exp(-np.abs(z)))))
def data(ks, h):
    X = np.concatenate([np.concatenate([charts[k]["X"], charts[k]["H"]], 1) if h else charts[k]["X"] for k in ks]); return X, np.concatenate([charts[k]["y"] for k in ks])
def mlp(**kw):
    def f(Xtr, ytr, Xte):
        sc = StandardScaler().fit(Xtr); m = MLPClassifier(random_state=0, **kw).fit(sc.transform(Xtr), ytr)
        p = np.clip(m.predict_proba(sc.transform(Xte))[:, 1], 1e-6, 1 - 1e-6); return np.log(p / (1 - p))
    return f
def hgb(Xtr, ytr, Xte):
    m = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.1, max_leaf_nodes=31, l2_regularization=1.0, random_state=0).fit(Xtr, ytr)
    p = np.clip(m.predict_proba(Xte)[:, 1], 1e-6, 1 - 1e-6); return np.log(p / (1 - p))
def logit_only(Xtr, ytr, Xte):
    m = HistGradientBoostingClassifier(max_iter=100, random_state=0).fit(Xtr[:, :2], ytr); p = np.clip(m.predict_proba(Xte[:, :2])[:, 1], 1e-6, 1 - 1e-6); return np.log(p / (1 - p))
methods = {"timing model's confidence + difficulty only": logit_only,
           "network as first tried (128x128, stops on a random 10% of rows)": mlp(hidden_layer_sizes=(128, 128), alpha=1e-4, batch_size=512, max_iter=40, early_stopping=True, n_iter_no_change=4),
           "network, small and restrained (64x64, strong shrinkage, 8 passes)": mlp(hidden_layer_sizes=(64, 64), alpha=1e-2, batch_size=512, max_iter=8),
           "network, 128x128, strong shrinkage, 6 passes": mlp(hidden_layer_sizes=(128, 128), alpha=3e-2, batch_size=1024, max_iter=6),
           "boosted trees": hgb}
for name, f in methods.items():
    out = []
    for h in (False, True):
        e = n = 0; t0 = time.time()
        for fo in range(3):
            Xtr, ytr = data([k for k in val if fold[k[1]] != fo], h); Xte, yte = data([k for k in val if fold[k[1]] == fo], h)
            e += err(f(Xtr, ytr, Xte), yte) * len(yte); n += len(yte)
        out.append(e / n)
    print(f"{name:66s} error without history {out[0]:.4f}   with the human's history {out[1]:.4f}   ({time.time() - t0:.0f} s for 3 fits)", flush=True)
