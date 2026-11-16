"""A simpler, low-variance version of the add-on test. At every candidate step position (peaks of v3's output) fit
   chance of a human step  ~  v3's own confidence  +  a weighted sum of the extra description at that moment
with strong shrinkage, always scored on songs left out of the fit (5 rounds by song). If a description carries
information v3 lacks, the error drops and F1 rises relative to using v3's confidence alone."""
import sys, json, pickle, numpy as np
sys.path.insert(0, "src")
from place import onset_frames, peaks, prf
from packs import POP_PACKS
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
S = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
P = pickle.load(open("runs/v3/probs_level.pkl", "rb"))
RATES = {"hpss": 100, "rhythm": 50, "whisper": 50, "tonal": 100, "stems": 100}
KINDS = {k: RATES[k] for k in (sys.argv[1].split(",") if len(sys.argv) > 1 else ["hpss", "rhythm", "whisper"])}
import pathlib
keys = sorted(k for k in P if k[0] == "val" and k[2] < 5 and k[1] in S and S[k[1]].get("q", 1) > 0 and all(pathlib.Path(f"data/hear/{kind}/{k[1]}.npy").exists() for kind in KINDS))
rows = {k: [] for k in ["logit", "y", "chart", "song", "frame"] + list(KINDS)}
feat_cache = {}
for ci, k in enumerate(keys):
    p = P[k].astype(np.float32); idx, st = peaks(p, 0.02)
    ref = onset_frames(S[k[1]], next(c for c in S[k[1]]["charts"] if c["slot"] == k[2]))
    y = np.array([np.abs(ref - i).min() <= 2 for i in idx]) if len(ref) else np.zeros(len(idx), bool)
    stc = np.clip(st, 1e-4, 1 - 1e-4)
    rows["logit"].append(np.log(stc / (1 - stc))); rows["y"].append(y); rows["chart"].append(np.full(len(idx), ci)); rows["song"].append(np.full(len(idx), k[1])); rows["frame"].append(idx)
    for kind, rate in KINDS.items():
        if (k[1], kind) not in feat_cache: feat_cache[(k[1], kind)] = np.load(f"data/hear/{kind}/{k[1]}.npy").astype(np.float32)
        x = feat_cache[(k[1], kind)]; f = np.clip(idx // (100 // rate), 1, len(x) - 2)
        rows[kind].append(np.concatenate([x[f - 1], x[f], x[f + 1]], 1))                  # the moment itself and its two neighbours
D = {k: np.concatenate(v) for k, v in rows.items()}
songs = np.array(sorted(set(D["song"]))); rng = np.random.default_rng(0); fold_of = dict(zip(songs, rng.integers(0, 5, len(songs)))); fold = np.array([fold_of[s] for s in D["song"]])
slot = np.array([keys[c][2] for c in D["chart"]]); onehot = np.eye(5)[slot]
pop = np.array([S[s]["pack"] in POP_PACKS for s in D["song"]])
print(f"{len(D['y'])} candidate positions in {len(keys)} validation charts ({len(songs)} songs); {D['y'].mean():.2f} of them are human steps")
def evaluate(name, extra):
    base = np.concatenate([D["logit"][:, None], onehot, onehot * D["logit"][:, None]], 1)       # v3 confidence, per difficulty
    X = base if extra is None else np.concatenate([base, extra], 1)
    oof = np.zeros(len(X))
    for f in range(5):
        tr, te = fold != f, fold == f
        sc = StandardScaler().fit(X[tr]); m = LogisticRegression(C=0.05, max_iter=300).fit(sc.transform(X[tr]), D["y"][tr])
        oof[te] = m.predict_proba(sc.transform(X[te]))[:, 1]
    err = -np.mean(D["y"] * np.log(oof + 1e-9) + (1 - D["y"]) * np.log(1 - oof + 1e-9))
    # F1 per chart with one threshold per difficulty tuned on these out-of-fit predictions
    f1 = {}
    grid = np.arange(0.1, 0.9, 0.02)
    by_chart = {}
    for ci in range(len(keys)):
        m = D["chart"] == ci; by_chart[ci] = (D["frame"][m], oof[m])
    refs = {ci: onset_frames(S[keys[ci][1]], next(c for c in S[keys[ci][1]]["charts"] if c["slot"] == keys[ci][2])) for ci in range(len(keys))}
    out = np.zeros(len(keys))
    for sl in range(5):
        cs = [ci for ci in range(len(keys)) if keys[ci][2] == sl]
        best = max((np.mean([prf(refs[ci], by_chart[ci][0][by_chart[ci][1] >= t])[2] for ci in cs]), t) for t in grid)
        for ci in cs: out[ci] = prf(refs[ci], by_chart[ci][0][by_chart[ci][1] >= best[1]])[2]
    ispop = np.array([S[k[1]]["pack"] in POP_PACKS for k in keys])
    print(f"{name:34s} error {err:.4f}   F1 all {out.mean():.4f}   pop {out[ispop].mean():.4f}   other {out[~ispop].mean():.4f}", flush=True)
evaluate("v3 confidence alone", None)
for kind in KINDS: evaluate(f"+ {kind}", D[kind])
evaluate("+ all of these", np.concatenate([D[k] for k in KINDS], 1))
