"""Rhythm 'habits': the chance in each choice is shared by all candidates at the same position inside the bar (a preference
that lasts the whole song), instead of drawn afresh per step. Agreement with the human chart and texture, benchmark test charts."""
import sys, json, numpy as np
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
    q = np.round(b * 12).astype(int); bars = {}
    for x in q: bars.setdefault(x // 48, []).append(x % 48)
    pats = {i: tuple(v) for i, v in bars.items() if len(v) >= 2}
    rep = sum(1 for i, p in pats.items() if len(p) >= 3 and any(pats.get(i - k) == p for k in (1, 2, 4, 8)))
    cnt = np.bincount((np.floor(b - b[0]) // 4).astype(int)).astype(float); cnt = cnt[:max(len(cnt) - 1, 1)]
    top4 = 100 * sum(sorted(np.unique([hash(p) for p in pats.values()], return_counts=True)[1])[-4:]) / max(len(pats), 1)
    return [run + 1, 100 * np.sum(g >= 2) / max(b[-1] - b[0], 1), np.abs(np.diff(cnt)).mean() if len(cnt) > 1 else 0, rep, 100 * len(set(pats.values())) / max(len(pats), 1), top4]
names = ["longest 8th run", "rests /100 beats", "bar-to-bar change", "bars repeating a rhythm", "different rhythms /100 bars", "4 favourites fill %"]
settings = [("human charts", None), ("consensus (today)", (0.0, False)), ("chance per step, 0.5", (0.5, False)), ("habit per bar position, 0.5", (0.5, True)), ("habit per bar position, 1.0", (1.0, True)), ("habit per bar position, 1.5", (1.5, True))]
for label, st in settings:
    res = {}
    for k in test:
        c = charts[k]; g = "Beginner-Medium" if k[2] < 3 else "Hard-Challenge"
        if st is None:
            est, f = c["ref"], 1.0
        else:
            temp, habit = st
            plain = R.decode(net, c["X"], c["off"], c["bpos"], c["idx"], c["T"], [bias[k[2]]])[0][0].sum()
            key = (np.round((c["bpos"] % 4) * 12).astype(int) % 48) if habit else None
            ch = R.decode(net, c["X"], c["off"], c["bpos"], c["idx"], c["T"], bias[k[2]] + np.linspace(-1.5, 1.5, 13), temp=temp, seed=hash(k[1]) % 9973, key=key)[0]
            est = c["idx"][ch[int(np.argmin(np.abs(ch.sum(1) - plain)))]]; f = prf(c["ref"], est)[2]
        t = tex(c, est)
        if t: res.setdefault(g, []).append([f] + t)
    for g in ("Beginner-Medium", "Hard-Challenge"):
        m = np.mean(res[g], 0); print(f"{label:28s} {g:16s} agreement {m[0]:.3f} | " + "; ".join(f"{n} {v:.1f}" for n, v in zip(names, m[1:])), flush=True)
