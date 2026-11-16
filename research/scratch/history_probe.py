"""Capacity check for 'decide each step knowing the earlier steps': at every candidate position (peaks of v3's output)
predict whether the human stepped, from (A) v3's confidence, (B) + what v3 thought a few beats/bars earlier and how busy
v3 expects the passage to be, (C1) + how busy the HUMAN chart has actually been so far, (C2) + the human's actual
pattern so far (stepped 1/2, 1, 2, 4, 8, 16 beats ago? time since their last step). Always scored on songs left out of
the fit (5 rounds by song, validation songs). Teacher-forced: the true history is given, which a generator would not have."""
import sys, pickle, numpy as np
sys.path.insert(0, "src")
from place import onset_frames, peaks, prf
from sklearn.ensemble import HistGradientBoostingClassifier
S = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
P = pickle.load(open(sys.argv[1], "rb"))
keys = sorted(k for k in P if k[0] == "val" and k[2] < 5 and k[1] in S and S[k[1]].get("q", 1) > 0)
OFFS = (0.5, 1, 2, 4, 8, 16)
cols = {n: [] for n in ("logit", "slot", "y", "chart", "song", "frame", "model_ctx", "dens", "pattern")}
for ci, k in enumerate(keys):
    p = P[k].astype(np.float32); idx, st = peaks(p, 0.02)
    ref = onset_frames(S[k[1]], next(c for c in S[k[1]]["charts"] if c["slot"] == k[2]))
    if len(ref) < 8 or len(idx) < 8:
        continue
    beats = np.load(f"data/beats/{k[1]}.npz")["beats"]
    period = float(np.median(np.diff(beats))) * 100 if len(beats) > 4 else 50.0          # frames per tracked beat
    T = len(p)
    human = np.zeros(T + 1); human[np.clip(ref, 0, T - 1)] = 1; hc = np.concatenate([[0], np.cumsum(human[:T])])
    near_h = np.maximum.reduce([np.roll(human[:T], d) for d in (-2, -1, 0, 1, 2)])
    near_p = np.maximum.reduce([np.roll(p, d) for d in (-2, -1, 0, 1, 2)])
    peak_mass = np.zeros(T); peak_mass[idx] = st; pc = np.concatenate([[0], np.cumsum(peak_mass)])
    back = lambda arr, f, off: np.where(f - off >= 0, arr[np.clip(np.round(f - off).astype(int), 0, T - 1)], 0.0)
    count = lambda c, f, sec: c[np.clip(f - 2, 0, T)] - c[np.clip(f - 2 - int(sec * 100), 0, T)]      # strictly before the candidate (3+ frames)
    prev = np.searchsorted(ref, idx - 2) - 1                                             # last human step at least 3 frames earlier
    since = np.where(prev >= 0, idx - ref[np.clip(prev, 0, None)], 2000) / period        # in beats
    stc = np.clip(st, 1e-4, 1 - 1e-4)
    cols["logit"].append(np.log(stc / (1 - stc))); cols["slot"].append(np.full(len(idx), k[2])); cols["chart"].append(np.full(len(idx), ci)); cols["song"].append(np.full(len(idx), k[1])); cols["frame"].append(idx)
    cols["y"].append(np.array([np.abs(ref - i).min() <= 2 for i in idx]))
    cols["model_ctx"].append(np.stack([back(near_p, idx, o * period) for o in OFFS] + [count(pc, idx, 2), count(pc, idx, 8), idx % period / period], 1))
    cols["dens"].append(np.stack([count(hc, idx, 2), count(hc, idx, 8)], 1))
    cols["pattern"].append(np.stack([back(near_h, idx, o * period) for o in OFFS] + [np.minimum(since, 16)], 1))
D = {k: np.concatenate(v) for k, v in cols.items()}
songs = np.array(sorted(set(D["song"]))); rng = np.random.default_rng(0); fold_of = dict(zip(songs, rng.integers(0, 5, len(songs)))); fold = np.array([fold_of[s] for s in D["song"]])
charts = np.unique(D["chart"])
refs = {ci: onset_frames(S[keys[ci][1]], next(c for c in S[keys[ci][1]]["charts"] if c["slot"] == keys[ci][2])) for ci in charts}
print(f"{len(D['y'])} candidate positions in {len(charts)} validation charts ({len(songs)} songs); {D['y'].mean():.2f} of them are human steps", flush=True)
base = np.stack([D["logit"], D["slot"]], 1)
first = None
def evaluate(name, parts):
    global first
    X = np.concatenate([base] + parts, 1); oof = np.zeros(len(X))
    for f in range(5):
        tr, te = fold != f, fold == f
        oof[te] = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.1, max_leaf_nodes=31, l2_regularization=1.0, random_state=0).fit(X[tr], D["y"][tr]).predict_proba(X[te])[:, 1]
    err = -np.mean(D["y"] * np.log(oof + 1e-9) + (1 - D["y"]) * np.log(1 - oof + 1e-9))
    first = first or err
    grid = np.arange(0.1, 0.9, 0.02); out = {}
    for sl in range(5):
        cs = [ci for ci in charts if keys[ci][2] == sl]
        sel = {ci: (D["frame"][D["chart"] == ci], oof[D["chart"] == ci]) for ci in cs}
        best = max((np.mean([prf(refs[ci], sel[ci][0][sel[ci][1] >= t])[2] for ci in cs]), t) for t in grid)[1]
        for ci in cs: out[ci] = prf(refs[ci], sel[ci][0][sel[ci][1] >= best])[2]
    hard = np.mean([v for ci, v in out.items() if keys[ci][2] >= 3]); easy = np.mean([v for ci, v in out.items() if keys[ci][2] < 3])
    print(f"{name:62s} error {err:.4f} ({err / first - 1:+.1%})   F1 {np.mean(list(out.values())):.3f} (Beginner-Medium {easy:.3f}, Hard-Challenge {hard:.3f})", flush=True)
evaluate("A  v3's confidence alone", [])
pat = D["pattern"]
print(f"candidates within 80 ms after a human step: {np.mean(pat[:, 6] * 0 + (np.concatenate(cols['pattern'])[:, 6] < 0) ):.3f}  (placeholder)") if False else None
evaluate("bars only: did the human step 4, 8, 16 beats ago", [D["model_ctx"], pat[:, 3:6]])
evaluate("beats only: 1/2, 1, 2 beats ago", [D["model_ctx"], pat[:, 0:3]])
evaluate("gap since the human's last step only", [D["model_ctx"], pat[:, 6:7]])
evaluate("everything except the gap", [D["model_ctx"], D["dens"], pat[:, 0:6]])
