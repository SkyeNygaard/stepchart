"""Where do long 16th runs come from? The bar model alone (validation charts, human bar lines, no generator around it) against the human charts.
python runs_check.py [guide values...]  - also the stronger-style test: the same charts written at several strengths of the style code."""
import sys, pickle, json
import numpy as np, torch
sys.path.insert(0, "src")
import bars
dev = torch.device("mps"); model, ck = bars.load_model("b2", dev); st, P = ck["styles"], ck["P"]
va = [r for r in pickle.load(open(f"{bars.DATA}/val.pkl", "rb")) if np.mean(r["pat"] >= 0) > 0.9 and len(r["pat"]) >= 16]
rng = np.random.default_rng(0); song_code = {}
for r in va: r["code"] = song_code.setdefault(r["song"], int(rng.choice(bars.NSTYLE, p=st["share"])) + 1)

def runs(pat):
    """(longest run of consecutive sixteenths, share of steps inside runs of 5+ sixteenths, share of bars that are 12+ sixteenths) of a chart's bars."""
    p = np.maximum(np.asarray(pat, np.int64), 0); bits = ((p[:, None] >> (3 * np.arange(16))) & 1).astype(bool).ravel()
    best = cur = 0; inside = 0
    for b in np.r_[bits, False]:
        if b: cur += 1
        else:
            best = max(best, cur); inside += cur if cur >= 5 else 0; cur = 0
    return best, inside / max(bits.sum(), 1), float(np.mean(bits.reshape(-1, 16).sum(1) >= 12))

def table(name, G):
    R = np.array([runs(g) for g in G]); slot = np.array([r["slot"] for r in va])
    print(f"{name:34s} " + " | ".join(f"{np.mean(R[slot == k, 0]):5.1f} {np.mean(R[slot == k, 1]):5.1%} {np.mean(R[slot == k, 2]):5.1%}" for k in (2, 3, 4)), flush=True)

print(f"{len(va)} validation charts. Per difficulty: longest run of sixteenths, steps inside runs of 5+, bars with 12+ sixteenths")
print(f"{'':34s} Medium              | Hard                | Challenge")
table("human charts", [r["pat"] for r in va])
G = bars.write_rhythms(model, ck, va, dev, seed=1); table("bar model alone", G)
for w in [float(x) for x in sys.argv[1:]]:
    Gw = bars.write_rhythms(model, ck, [dict(r, guide=w) for r in va], dev, seed=1)
    D = np.array([bars.describe(g, 48) for g in Gw]); codes = np.array([r["code"] for r in va])
    per = np.array([D[codes == k].mean(0) for k in range(1, 8)])          # style 8 is too rare to average
    H = np.array([bars.describe(r["pat"], 48) for r in va]); hc = np.array([bars.style_code(r["pat"], r["slot"], st, 48) for r in va])
    hper = np.array([H[hc == k].mean(0) for k in range(1, 8)])
    agree = np.mean([2 * bars.pop(h[h >= 0] & g[h >= 0]).sum() / max(bars.pop(h[h >= 0]).sum() + bars.pop(g[h >= 0]).sum(), 1) for h, g in zip([r["pat"] for r in va], Gw)])
    print(f"style strength {w}: overlap with human {agree:.3f}; spread between the seven styles' averages (human charts grouped by their own style in brackets): bar same as the one before {per[:, 0].std():.3f} ({hper[:, 0].std():.3f}), "
          f"change bar to bar {per[:, 2].std():.3f} ({hper[:, 2].std():.3f}), different rhythms {per[:, 1].std():.1f} ({hper[:, 1].std():.1f}), empty bars {per[:, 4].std():.3f} ({hper[:, 4].std():.3f}); different rhythms per 100 bars overall {D[:, 1].mean():.1f}", flush=True)
    table(f"  runs at strength {w}", Gw)
