"""Can a small learned model pick each chart's number of steps better than the confidence rule?
Features come only from the timing model's output and from what was asked for. It is fitted on validation charts
(with cross-validation to see whether it helps at all) and then applied once to the benchmark."""
import sys, json, pickle, numpy as np
sys.path.insert(0, "src")
from place import peaks, prf, onset_frames
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.model_selection import KFold
S = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
bench = set(json.load(open("data/benchmark_test_ids.json")))
P = {k: v.astype(np.float32) for k, v in pickle.load(open("runs/v3/probs_level.pkl", "rb")).items()}
keys = [k for k in P if k[0] == "val" or k[1] in bench]
chart = {k: next(c for c in S[k[1]]["charts"] if c["slot"] == k[2]) for k in keys}
ref = {k: onset_frames(S[k[1]], chart[k]) for k in keys}
pk = {k: peaks(P[k], 0.02) for k in keys}
val = [k for k in keys if k[0] == "val"]; test = [k for k in keys if k[0] == "test"]; gold = [k for k in test if S[k[1]].get("gold")]
def best_count(k):
    idx, st = pk[k]; order = np.argsort(-st); best = (0, 1)
    for n in np.unique(np.round(np.geomspace(max(len(ref[k]) * 0.5, 4), max(len(ref[k]) * 1.6, 8), 28)).astype(int)):
        n = min(n, len(idx)); f = prf(ref[k], np.sort(idx[order[:n]]))[2]
        if f > best[0]: best = (f, n)
    return best[1]
def feats(k):
    idx, st = pk[k]; s = S[k[1]]; dur = s["seconds"]
    return [k[2], {"ddr_ac": 0, "ddr_cs": 1, "itg": 2, "community": 3}[s["style"]], chart[k]["meter"], dur, np.log(st.sum() / dur + 1e-3)] + \
           [np.log(((st >= t).sum() + 1) / dur) for t in (0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.7)] + [st.mean(), np.median(st), (st > 0.5).mean()]
X = {k: feats(k) for k in keys}
y = {k: np.log(best_count(k) / S[k[1]]["seconds"]) for k in val}
def score(model, ks):
    out = []
    for k in ks:
        n = int(round(np.exp(model.predict([X[k]])[0]) * S[k[1]]["seconds"])); idx, st = pk[k]
        out.append(prf(ref[k], np.sort(idx[np.argsort(-st)[:max(min(n, len(idx)), 1)]]))[2])
    return np.array(out)
songs = sorted({k[1] for k in val}); cv = []
for tr, te in KFold(5, shuffle=True, random_state=0).split(songs):
    trs = {songs[i] for i in tr}
    m = GradientBoostingRegressor(n_estimators=200, max_depth=3, learning_rate=0.05, subsample=0.8, random_state=0).fit([X[k] for k in val if k[1] in trs], [y[k] for k in val if k[1] in trs])
    cv.append(score(m, [k for k in val if k[1] not in trs]))
print(f"validation, cross-validated by song: learned step count {np.concatenate(cv).mean():.4f}   (confidence rule on validation: 0.7739; one threshold per difficulty: 0.7636)")
m = GradientBoostingRegressor(n_estimators=200, max_depth=3, learning_rate=0.05, subsample=0.8, random_state=0).fit([X[k] for k in val], [y[k] for k in val])
print(f"benchmark: learned step count {score(m, test).mean():.4f}   gold {score(m, gold).mean():.4f}   (confidence rule: 0.7860 / 0.7801)")
print(f"reference: the best possible count per chart (what the learner is trying to predict): {np.mean([prf(ref[k], np.sort(pk[k][0][np.argsort(-pk[k][1])[:best_count(k)]]))[2] for k in test]):.4f}")
