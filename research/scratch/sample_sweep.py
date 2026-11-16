"""Rhythm by weighted chance: agreement with the human chart and texture, for several temperatures. Benchmark test charts, timing only."""
import sys, json, pickle, numpy as np
sys.path.insert(0, "src")
import rhythm as R
from place import prf
charts, S = R.load_charts(); net, d = R.load("runs/rhythm.pkl"); bias = {int(k): v for k, v in d["bias"].items()}
bench = set(json.load(open("data/benchmark_test_ids.json"))); test = [k for k in charts if k[0] == "test" and k[1] in bench]
def tex(c, frames):
    b = c["to_beat"](np.asarray(frames, float)); g = np.diff(b)
    if len(g) < 8: return None
    run = cur = 0
    for m in g <= 0.55:
        cur = cur + 1 if m else 0; run = max(run, cur)
    bars = np.bincount((np.floor(b - b[0]) // 4).astype(int)).astype(float); bars = bars[:max(len(bars) - 1, 1)]
    return [run + 1, 100 * np.sum(g >= 2) / max(b[-1] - b[0], 1), bars.std() / max(bars.mean(), 1e-6), np.abs(np.diff(bars)).mean() if len(bars) > 1 else 0, 100 * np.mean(g <= 0.27)]
names = ["longest run of 8ths or faster", "rests of 2+ beats per 100 beats", "steps per bar: spread (std/mean)", "steps per bar: change bar to bar", "gaps of a 16th or less, %"]
for temp in (None, 0.0, 0.4, 0.7, 1.0):
    res = {}
    for k in test:
        c = charts[k]; g = "Beginner-Medium" if k[2] < 3 else "Hard-Challenge"
        if temp is None:
            est = c["ref"]; f = 1.0
        else:
            # same number of steps as the plain setting writes, so only the kind of choice changes
            plain = R.decode(net, c["X"], c["off"], c["bpos"], c["idx"], c["T"], [bias[k[2]]])[0][0].sum()
            bs = bias[k[2]] + np.linspace(-1.5, 1.5, 13); ch = R.decode(net, c["X"], c["off"], c["bpos"], c["idx"], c["T"], bs, temp=temp, seed=hash(k[1]) % 9973)[0]
            est = c["idx"][ch[int(np.argmin(np.abs(ch.sum(1) - plain)))]]; f = prf(c["ref"], est)[2]
        t = tex(c, est)
        if t: res.setdefault(g, []).append([f] + t)
    label = "human charts" if temp is None else f"chooser, temperature {temp}"
    for g in ("Beginner-Medium", "Hard-Challenge"):
        m = np.mean(res[g], 0)
        print(f"{label:26s} {g:16s} agreement with the human chart {m[0]:.3f} | " + "; ".join(f"{n} {v:.2f}" for n, v in zip(names, m[1:])), flush=True)
