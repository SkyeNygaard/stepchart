"""Decision rules on v3's cached predictions (level mode). Tuned on validation, applied once to the benchmark."""
import sys, json, pickle, numpy as np
sys.path.insert(0, "src")
from place import peaks, prf, onset_frames
S = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
bench = set(json.load(open("data/benchmark_test_ids.json")))
name = sys.argv[1] if len(sys.argv) > 1 else "v3"
P = {k: v.astype(np.float32) for k, v in pickle.load(open(f"runs/{name}/probs_level.pkl", "rb")).items()}
keys = [k for k in P if k[0] == "val" or k[1] in bench]
ref = {k: onset_frames(S[k[1]], next(c for c in S[k[1]]["charts"] if c["slot"] == k[2])) for k in keys}
val = [k for k in keys if k[0] == "val"]; test = [k for k in keys if k[0] == "test"]; gold = [k for k in test if S[k[1]].get("gold")]
grid = np.arange(0.05, 0.9, 0.0125)
pk = {k: peaks(P[k], 0.02) for k in keys}                       # candidate peaks once
f_at = lambda k, t: prf(ref[k], pk[k][0][pk[k][1] >= t])[2]
def report(label, pick):
    print(f"{label:58s} benchmark {np.mean([pick(k) for k in test]):.4f}   gold {np.mean([pick(k) for k in gold]):.4f}   validation {np.mean([pick(k) for k in val]):.4f}")
# 1. one threshold per difficulty (the standard rule)
thr = {sl: grid[int(np.argmax([np.mean([f_at(k, t) for k in val if k[2] == sl]) for t in grid]))] if any(k[2] == sl for k in val) else 0.3 for sl in range(6)}
report("one threshold per difficulty", lambda k: f_at(k, thr[k[2]]))
# 2. one threshold per (chart family, difficulty)
thr2 = {}
for st in ("ddr_ac", "ddr_cs", "itg", "community"):
    for sl in range(6):
        sub = [k for k in val if k[2] == sl and S[k[1]]["style"] == st]
        thr2[(st, sl)] = grid[int(np.argmax([np.mean([f_at(k, t) for k in sub]) for t in grid]))] if len(sub) >= 15 else thr[sl]
report("one threshold per (family, difficulty)", lambda k: f_at(k, thr2[(S[k[1]]["style"], k[2])]))
# 3. expected-score rule: per-chart number of steps from calibrated confidence
cal = {}
for sl in range(6):
    xs = [pk[k][1] for k in val if k[2] == sl]
    if not xs: continue
    ys = [np.array([np.abs(ref[k] - i).min() <= 2 for i in pk[k][0]]) for k in val if k[2] == sl]
    x, y = np.concatenate(xs), np.concatenate(ys).astype(float)
    edges = np.quantile(x, np.linspace(0, 1, 41)); mid, rate = [], []
    for a, b in zip(edges[:-1], edges[1:]):
        m = (x >= a) & (x <= b)
        if m.sum(): mid.append(x[m].mean()); rate.append(y[m].mean())
    cal[sl] = (np.array(mid), np.maximum.accumulate(np.array(rate)))
def expected(k, bias):
    idx, st = pk[k]; p = np.interp(st, *cal.get(k[2], cal[3])); order = np.argsort(-p); ps = p[order]
    score = 2 * np.cumsum(ps) / (np.arange(1, len(ps) + 1) + bias * ps.sum())
    return prf(ref[k], np.sort(idx[order[: int(score.argmax()) + 1]]))[2]
b = max((np.mean([expected(k, x) for k in val]), x) for x in (0.8, 0.9, 1.0, 1.1))[1]
report(f"per-chart step count from own confidence (scale {b})", lambda k: expected(k, b))
report("reference: best threshold per chart (not achievable)", lambda k: max(f_at(k, t) for t in grid[::2]))
report("reference: told the exact number of steps", lambda k: prf(ref[k], peaks(P[k], count=len(ref[k]))[0])[2])
