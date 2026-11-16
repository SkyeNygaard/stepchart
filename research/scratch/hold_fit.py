"""Freeze lengths: the arrow model alone on human step times, drawn several ways, against the human freezes of the same
charts. A setting is (sharpness of the draw, weight on "ends exactly on the next step", weight on "runs past it").
  python hold_fit.py [charts=200] "T,w_on,w_past" ...        e.g. 0.5,1,1 (in use)  1,1,1 (plain)  1,2,0.3"""
import sys, json, math, numpy as np, torch
sys.path.insert(0, "src")
from arrows import Charts, load_model, write_arrows_many, step_audio, dur_beats
n = int(sys.argv[1]) if len(sys.argv) > 1 else 200; sets = [a if a[0] == "h" else tuple(float(x) for x in a.split(",")) for a in sys.argv[2:]] or [(0.5, 1, 1), (1, 1, 1)]
meta = json.load(open("runs/meta.json")); model = load_model(meta["arrows"], "cpu"); va = Charts("val", augment=False)
rng = np.random.default_rng(0); pick = [va.items[i] for i in rng.permutation(len(va.items))[:n]]; grp = lambda slot: 0 if slot < 2 else 1 if slot == 2 else 2
def measure(beat, state, length, R):
    for i in np.flatnonzero((state == 2).any(1))[:-1] if len(beat) > 1 else []:
        if i + 1 >= len(beat) or length[i].max() <= 0: continue
        L = float(length[i].max()); gap = float(beat[i + 1] - beat[i]); R.append((L, -1 if L < gap - 1e-3 else 0 if L <= gap + 1e-3 else 1))
H = [[] for _ in range(3)]; charts = []
for j, (arr, slot, style, lognps) in enumerate(pick):
    measure(arr["beat"], arr["state"], np.where(arr["dur"] >= 0, np.vectorize(dur_beats)(np.maximum(arr["dur"], 0)), 0.0), H[grp(slot)])
    aud = step_audio(np.load(f"data/feat/{arr['song']}.npy", mmap_mode="r"), np.round(arr["t"] * 100).astype(int) + arr["lag"])
    charts.append(dict(t=arr["t"], beat=arr["beat"], slot=slot, style=style, nps=math.exp(lognps), audio=aud, pack=arr["pack"], meter=arr["meter"], seed=j, sty=(10 * arr["jump_share"], 10 * arr["hold_share"], 1)))
def show(label, R):
    out = []
    for r in R + [sum(R, [])]:
        a = np.array(r); L, k = a[:, 0], a[:, 1]
        out.append(f"{np.mean(k < 0):3.0%} {np.mean(k == 0):3.0%} {np.mean(k > 0):3.0%} | {np.mean(L == 0.25):4.1%} {np.mean(L == 0.5):4.1%} {np.mean(L == 1):4.1%} {np.mean(L == 2):4.1%} | {L.mean():.2f}")
    print(f"  {label:22s} " + "  ||  ".join(out), flush=True)
def dist(R, Hh):
    """How far the length mix is from the human one: half the summed difference of shares over (length, before/on/past), 0 = identical, all freezes together."""
    from collections import Counter
    a, b = Counter(map(tuple, sum(R, []))), Counter(map(tuple, sum(Hh, []))); na, nb = sum(a.values()), sum(b.values())
    return 0.5 * sum(abs(a[k] / na - b[k] / nb) for k in set(a) | set(b))
print(f"{n} validation charts. Per group (Beginner-Easy || Medium || Hard and up || all): ends before / on / past the next step | a quarter beat, half a beat, one beat, two beats long | mean beats")
show("human", H)
for st in sets:
    O = [[] for _ in range(3)]
    kw = dict(hold_model=dict(np.load(f"runs/{st}.npz"))) if isinstance(st, str) else dict(hold_temp=st[0], hold_fit=None if st[1:] == (1, 1) else st[1:])
    for k in range(0, n, 50):
        for (arr, slot, *_), out in zip(pick[k:k + 50], write_arrows_many(model, charts[k:k + 50], "cpu", **kw)):
            measure(np.array([x[0] for x in out]), np.array([x[1] for x in out]), np.array([x[2] for x in out]), O[grp(slot)])
    show(f"length model {st}" if isinstance(st, str) else f"draw {st[0]:g}, on x{st[1]:g}, past x{st[2]:g}", O); print(f"      distance from the human mix of lengths (0 = identical): {dist(O, H):.3f}")
