"""Decision-rule experiments on cached predictions. Everything is tuned on validation charts and then applied once to
the frozen benchmark (172 test songs)."""
import sys, json, pickle, numpy as np
sys.path.insert(0, "src")
from place import peaks, prf, onset_frames
S = {s["id"]: s for s in pickle.load(open("data/index_v2.pkl", "rb"))}
bench = set(json.load(open("data/benchmark_test_ids.json")))
P = {m: pickle.load(open(f"runs/{m}/probs_typical.pkl", "rb")) for m in ("v1", "v2")}
keys = [k for k in P["v2"] if k in P["v1"] and (k[0] == "val" or k[1] in bench)]
ref = {k: onset_frames(S[k[1]], next(c for c in S[k[1]]["charts"] if c["slot"] == k[2])) for k in keys}
val = [k for k in keys if k[0] == "val"]; test = [k for k in keys if k[0] == "test"]
print(len(val), "validation charts,", len(test), "benchmark charts")
grid = np.arange(0.05, 0.9, 0.0125)

def fixed_threshold(prob, name):
    """Baseline rule: one threshold per difficulty, tuned on validation."""
    thr = {}
    for slot in range(6):
        sub = [k for k in val if k[2] == slot]
        thr[slot] = grid[int(np.argmax([np.mean([prf(ref[k], peaks(prob[k].astype(np.float32), t)[0])[2] for k in sub]) for t in grid]))] if sub else 0.3
    f = [prf(ref[k], peaks(prob[k].astype(np.float32), thr[k[2]])[0])[2] for k in test]
    print(f"{name:52s} benchmark {np.mean(f):.4f}   (validation {np.mean([prf(ref[k], peaks(prob[k].astype(np.float32), thr[k[2]])[0])[2] for k in val]):.4f})")
    return thr, np.array(f)

thr2, f2 = fixed_threshold(P["v2"], "v2 alone, one threshold per difficulty")
thr1, f1 = fixed_threshold(P["v1"], "v1 alone")
for w in (0.3, 0.5):
    ens = {k: (w * P["v1"][k].astype(np.float32) + (1 - w) * P["v2"][k].astype(np.float32)) for k in keys}
    fixed_threshold(ens, f"average of v1 and v2 (weight {w} on v1)")
geo = {k: np.sqrt(P["v1"][k].astype(np.float32) * P["v2"][k].astype(np.float32)) for k in keys}
fixed_threshold(geo, "geometric mean of v1 and v2")

# expected-score rule: turn peak height into "chance this peak matches a human step" (learned on validation), then for
# each chart keep the k strongest peaks, with k chosen to maximise the expected score 2*sum(p_top_k)/(k + expected steps)
def calibrate(prob):
    xs, ys = {s: [] for s in range(6)}, {s: [] for s in range(6)}
    for k in val:
        idx, st = peaks(prob[k].astype(np.float32), 0.02)
        r = ref[k]; hit = np.array([np.abs(r - i).min() <= 2 if len(r) else False for i in idx])
        xs[k[2]].append(st); ys[k[2]].append(hit)
    cal = {}
    for s in range(6):
        if not xs[s]: continue
        x, y = np.concatenate(xs[s]), np.concatenate(ys[s]).astype(float)
        edges = np.quantile(x, np.linspace(0, 1, 41)); mid, rate = [], []
        for a, b in zip(edges[:-1], edges[1:]):
            m = (x >= a) & (x <= b)
            if m.sum(): mid.append(x[m].mean()); rate.append(y[m].mean())
        cal[s] = (np.array(mid), np.maximum.accumulate(np.array(rate)))
    return cal

def expected_rule(prob, cal, k, bias=1.0):
    idx, st = peaks(prob[k].astype(np.float32), 0.02)
    slot = k[2] if k[2] in cal else 3
    p = np.interp(st, *cal[slot]); order = np.argsort(-p); ps = p[order]
    n_hat = bias * ps.sum()
    score = 2 * np.cumsum(ps) / (np.arange(1, len(ps) + 1) + n_hat)
    return np.sort(idx[order[: int(score.argmax()) + 1]])

for name, prob in (("v2", P["v2"]), ("average v1+v2", {k: 0.5 * (P["v1"][k].astype(np.float32) + P["v2"][k].astype(np.float32)) for k in keys})):
    cal = calibrate(prob)
    best = max((np.mean([prf(ref[k], expected_rule(prob, cal, k, b))[2] for k in val]), b) for b in (0.8, 0.9, 1.0, 1.1, 1.2))
    f = [prf(ref[k], expected_rule(prob, cal, k, best[1]))[2] for k in test]
    print(f"{name + ': per-chart step count from own confidence':52s} benchmark {np.mean(f):.4f}   (validation {best[0]:.4f}, count scale {best[1]})")
orc = [prf(ref[k], peaks(P['v2'][k].astype(np.float32), count=len(ref[k]))[0])[2] for k in test]
print(f"{'reference: v2 told the exact number of steps':52s} benchmark {np.mean(orc):.4f}")
bestthr = [max(prf(ref[k], peaks(P['v2'][k].astype(np.float32), t)[0])[2] for t in grid[::2]) for k in test]
print(f"{'reference: v2 with the best threshold per chart':52s} benchmark {np.mean(bestthr):.4f}")
