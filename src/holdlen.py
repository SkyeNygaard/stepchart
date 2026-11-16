"""How long a freeze lasts. A small network trained on human charts only, used in place of the arrow model's own
length guess, which a critic network recognised our charts by twice (README, Results 18): that guess was trained from
a frozen copy of the arrow model's state with a tenth of its belief spread evenly over all 40 lengths, and it ended a
freeze exactly on the next step 25% of the time where human charts do 51%.

It sees, for a freeze starting at a step: how far away the next four steps are, where in the beat and the bar it starts,
the tempo, the difficulty and level, the chart family, whether another panel is hit at the same moment, and the lengths
of the chart's two previous freezes (a chart's author tends to reuse a length). It does not hear the audio: silencing the
audio changed nothing in what the critic could tell.

  python src/holdlen.py train [name=h1] [epochs=12]   -> runs/<name>.npz (weights as plain arrays, 0.5 MB)
  python src/holdlen.py check
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np

NDUR, NIN = 40, 229
DUR_BEATS = np.array([(c + 1) / 4 if c < 32 else float(c - 32 + 9) for c in range(NDUR)])     # the same classes as arrows.dur_beats


def dur_class(beats):
    q = max(round(float(beats) * 4), 1)
    return int(q - 1 if q <= 32 else 32 + min(max(-(-q // 4) - 9, 0), 7))


def inputs(beat, t, i, slot, meter, style, other, last):
    """The network's view of a freeze starting at step i. beat, t: every step of the chart (beats, seconds). other: is
    another panel hit at this step. last: the chart's earlier freezes, newest first, as (length in beats, start beat)."""
    n = len(beat); x = np.zeros(NIN, np.float32); log = lambda v: np.log2(1 + min(v, 32.0)) / 5
    for k in range(4):
        if i + 1 + k < n:
            g = beat[i + 1 + k] - beat[i]; x[120 + k] = log(g)
            if k < 3: x[40 * k + dur_class(min(g, 16))] = 1
        else:
            x[120 + k] = 1
    x[124] = log(beat[i] - beat[i - 1]) if i else 1
    f = beat[i] % 1; x[125 + (0 if min(f, 1 - f) < 0.02 else 1 if abs(f - 0.5) < 0.02 else 2 if min(abs(f - 0.25), abs(f - 0.75)) < 0.02 else 3)] = 1
    x[129 + int(beat[i] + 0.02) % 4] = 1
    a, b = (i, i + 1) if i + 1 < n else (i - 1, i)
    x[133] = min(max((t[b] - t[a]) / max(beat[b] - beat[a], 1e-6), 0.2), 1.5) if n > 1 else 0.5      # seconds per beat
    x[134 + min(slot, 4)] = 1; x[139] = meter / 20; x[140 + min(style, 3)] = 1; x[144] = float(other)
    for k in range(2):
        if k < len(last):
            x[145 + 41 * k + dur_class(last[k][0])] = 1; x[227 + k] = log(beat[i] - last[k][1])
        else:
            x[145 + 41 * k + 40] = 1; x[227 + k] = 1
    return x


def chances(W, x, room=1e9):
    """Chance of each of the 40 lengths; lengths over `room` beats (the cap on steps inside a freeze) are ruled out."""
    h = x
    for k in range(len(W) // 2 - 1):
        h = W[f"w{k}"] @ h + W[f"b{k}"]; h = h * 0.5 * (1 + np.tanh(0.7978845608 * (h + 0.044715 * h ** 3)))      # GELU (tanh form)
    z = (W[f"w{len(W) // 2 - 1}"] @ h + W[f"b{len(W) // 2 - 1}"]).astype(np.float64); z[DUR_BEATS > room + 1e-3] = -1e9
    if z.max() < -1e8: z[0] = 0                                  # no room at all: the shortest
    e = np.exp(z - z.max()); return e / e.sum()


def rows(split):
    """Every human freeze of a split as (inputs, length class, the chart's weight)."""
    from arrows import Charts
    X, Y, Wt = [], [], []
    for a, slot, style, _ in Charts(split, augment=False).items:
        last = []
        for i in np.flatnonzero((a["state"] == 2).any(1)):
            for p in np.flatnonzero(a["state"][i] == 2):
                X.append(inputs(a["beat"], a["t"], i, slot, a["meter"], style, (a["state"][i] > 0).sum() > 1, last)); Y.append(a["dur"][i, p]); Wt.append(a["q"])
                last.insert(0, (DUR_BEATS[a["dur"][i, p]], a["beat"][i]))
    return np.array(X), np.array(Y), np.array(Wt, np.float32)


def train(name, epochs):
    import torch, torch.nn as nn, torch.nn.functional as F
    torch.manual_seed(0); (X, Y, Wt), (Xv, Yv, Wv) = rows("train"), rows("val")
    net = nn.Sequential(nn.Linear(NIN, 256), nn.GELU(approximate="tanh"), nn.Dropout(0.1), nn.Linear(256, 256), nn.GELU(approximate="tanh"), nn.Dropout(0.1), nn.Linear(256, NDUR))
    X, Y, Wt, Xv, Yv = torch.from_numpy(X), torch.from_numpy(Y), torch.from_numpy(Wt), torch.from_numpy(Xv), torch.from_numpy(Yv)
    opt = torch.optim.AdamW(net.parameters(), 2e-3, weight_decay=0.01); sched = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, total_steps=epochs * (len(X) // 1024 + 1))
    base = -np.log(np.bincount(Y.numpy(), minlength=NDUR)[Yv.numpy()] / len(Y) + 1e-9).mean(); best = 9e9
    print(f"{len(X)} human freezes to learn from, {len(Xv)} held out. Surprise per held-out freeze (lower is better; knowing only how common each length is: {base:.3f})", flush=True)
    for ep in range(epochs):
        net.train(); perm = torch.randperm(len(X))
        for k in range(0, len(X), 1024):
            b = perm[k:k + 1024]; loss = (F.cross_entropy(net(X[b]), Y[b], reduction="none") * Wt[b]).sum() / Wt[b].sum(); opt.zero_grad(); loss.backward(); opt.step(); sched.step()
        net.eval()
        with torch.no_grad(): v = float(F.cross_entropy(net(Xv), Yv))
        print(f"  round {ep + 1}: {v:.3f}", flush=True)
        if v < best:
            best = v; lin = [m for m in net if isinstance(m, nn.Linear)]
            np.savez(f"runs/{name}.npz", **{f"w{k}": m.weight.detach().numpy() for k, m in enumerate(lin)}, **{f"b{k}": m.bias.detach().numpy() for k, m in enumerate(lin)})
    W = dict(np.load(f"runs/{name}.npz")); p = np.array([chances(W, x)[y] for x, y in zip(Xv[:500].numpy(), Yv[:500].numpy())])
    with torch.no_grad(): q = F.softmax(net(Xv[:500]), -1)[torch.arange(500), Yv[:500]].numpy()
    print(f"best {best:.3f}; the plain-array version agrees with the trained one to {np.abs(p - q).max():.4f}" + ("" if best == v else " (an earlier round was saved, so this compares the last round)"))


def demo():
    beat = np.array([0.0, 1.0, 2.0, 4.0, 4.5]); t = beat * 0.5
    x = inputs(beat, t, 1, 2, 9, 0, False, [(1.0, 0.0)])
    assert x.shape == (NIN,) and x[dur_class(1.0)] == 1 and x[40 + dur_class(3.0)] == 1 and x[80 + dur_class(3.5)] == 1       # next steps 1, 3 and 3.5 beats on
    assert x[125] == 1 and x[129 + 1] == 1 and abs(x[133] - 0.5) < 1e-6 and x[136] == 1 and x[145 + dur_class(1.0)] == 1 and x[145 + 41 + 40] == 1
    assert inputs(beat, t, 4, 0, 1, 0, True, [])[:120].sum() == 0 and inputs(beat, t, 4, 0, 1, 0, True, [])[127 - 1] == 1      # last step, on the half beat
    assert [dur_class(b) for b in (0.25, 1, 8, 9, 16, 40)] == [0, 3, 31, 32, 39, 39] and all(dur_class(DUR_BEATS[c]) == c for c in range(NDUR))
    rng = np.random.default_rng(0); W = {"w0": rng.normal(size=(8, NIN)), "b0": np.zeros(8), "w1": rng.normal(size=(NDUR, 8)), "b1": np.zeros(NDUR)}
    p = chances(W, x, room=1.0); assert abs(p.sum() - 1) < 1e-9 and p[4:].sum() == 0 and chances(W, x, room=0.1)[0] == 1
    print("holdlen.py self-check passed")


if __name__ == "__main__":
    a = dict(v.split("=", 1) for v in sys.argv[2:])
    train(a.get("name", "h1"), int(a.get("epochs", 12))) if len(sys.argv) > 1 and sys.argv[1] == "train" else demo()
