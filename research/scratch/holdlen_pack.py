"""Would the freeze-length model do better told which game release (pack) a chart is from, as the timing and arrow models are?
h1's inputs plus a one-hot of the pack; trained the same way; then easy arcade charts (levels 1-5) redrawn in human
surroundings: with each chart's own pack, and with the generator's default pack for every chart. Scratch only: writes runs/h2.npz."""
import sys, pickle, collections, numpy as np, torch, torch.nn as nn, torch.nn.functional as F
sys.path.insert(0, "src"); import holdlen
from arrows import Charts, chart_arrays, HOLD_INSIDE
from place import usable
from place3 import PACK_INDEX, meter_index
NP = max(PACK_INDEX.values()) + 1; NIN = holdlen.NIN + NP
def rows(split):
    X, Y, Wt = [], [], []
    for a, slot, style, _ in Charts(split, augment=False).items:
        last = []
        for i in np.flatnonzero((a["state"] == 2).any(1)):
            for p in np.flatnonzero(a["state"][i] == 2):
                x = np.zeros(NIN, np.float32); x[:holdlen.NIN] = holdlen.inputs(a["beat"], a["t"], i, slot, a["meter"], style, (a["state"][i] > 0).sum() > 1, last); x[holdlen.NIN + a["pack"]] = 1
                X.append(x); Y.append(a["dur"][i, p]); Wt.append(a["q"]); last.insert(0, (holdlen.DUR_BEATS[a["dur"][i, p]], a["beat"][i]))
    return map(torch.from_numpy, (np.array(X), np.array(Y), np.array(Wt, np.float32)))
torch.manual_seed(0); (X, Y, Wt), (Xv, Yv, _) = rows("train"), rows("val")
def fit(cols, epochs=12, wide=256):
    torch.manual_seed(0); net = nn.Sequential(nn.Linear(cols, wide), nn.GELU(approximate="tanh"), nn.Dropout(0.1), nn.Linear(wide, wide), nn.GELU(approximate="tanh"), nn.Dropout(0.1), nn.Linear(wide, 40))
    opt = torch.optim.AdamW(net.parameters(), 2e-3, weight_decay=0.01); sched = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, total_steps=epochs * (len(X) // 1024 + 1)); best, keep = 9e9, None
    for ep in range(epochs):
        net.train(); perm = torch.randperm(len(X))
        for k in range(0, len(X), 1024):
            b = perm[k:k + 1024]; loss = (F.cross_entropy(net(X[b][:, :cols]), Y[b], reduction="none") * Wt[b]).sum() / Wt[b].sum(); opt.zero_grad(); loss.backward(); opt.step(); sched.step()
        net.eval()
        with torch.no_grad(): v = float(F.cross_entropy(net(Xv[:, :cols]), Yv))
        if v < best: best, keep = v, {f"{n}{k}": getattr(m, a).detach().numpy().copy() for k, m in enumerate(m for m in net if isinstance(m, nn.Linear)) for n, a in (("w", "weight"), ("b", "bias"))}
    return best, keep
b1, W1 = fit(holdlen.NIN); b2, W2 = fit(NIN); print(f"held-out surprise per freeze: without the pack {b1:.3f}, with it {b2:.3f}", flush=True)
np.savez("runs/h2.npz", **W2)
for split in ("val", "test"):
    S = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == split and usable(s) and s["style"] == "ddr_ac"]; C = collections.defaultdict(collections.Counter); nc = 0
    for s in S:
        for c in s["charts"]:
            if c["slot"] > 4 or not 1 <= c["meter"] <= 5 or c["n_stops"] or c["is_step"].sum() < 30: continue
            a = chart_arrays(c); beat, t, st = a["beat"], a["t"], a["state"]; n = len(beat); nc += 1
            for nm, W, pk in (("h1 (no pack)", W1, None), ("own pack", W2, PACK_INDEX.get(s["pack"], 0)), ("default pack 9604", W2, PACK_INDEX[9604])):
                last = []; rng = np.random.default_rng(nc)
                for i in np.flatnonzero((st == 2).any(1)):
                    if i + 1 >= n: continue
                    g = round(float(beat[i + 1] - beat[i]) * 4) / 4
                    for p in np.flatnonzero(st[i] == 2):
                        k = i + 1 + HOLD_INSIDE[c["slot"]]; room = beat[k] - beat[i] if k < n else 1e9; x = holdlen.inputs(beat, t, i, c["slot"], meter_index(c["meter"]), 0, (st[i] > 0).sum() > 1, last)
                        if pk is not None: x = np.r_[x, np.eye(NP, dtype=np.float32)[pk]]
                        L = float(holdlen.DUR_BEATS[rng.choice(40, p=holdlen.chances(W, x, room))]); last.insert(0, (L, beat[i])); C[nm][(L, g)] += 1
                        if nm == "own pack": C["human"][(float(holdlen.DUR_BEATS[a["dur"][i, p]]), g)] += 1
    for nm in ("human", "h1 (no pack)", "own pack", "default pack 9604"):
        c = C[nm]; tot = sum(c.values()); on = sum(v for (L, g), v in c.items() if abs(L - g) < 0.01); g2 = sum(v for (L, g), v in c.items() if g == 2)
        print(f"  {split} ({nc} arcade charts, levels 1-5) {nm:18s}: ends on the next step {on / tot:.0%}; when it is 2 beats away {c[(2.0, 2.0)] / max(g2, 1):.0%}; commonest " + ", ".join(f"({a:g}, {b:g}) {v / tot:.0%}" for (a, b), v in c.most_common(5)), flush=True)
