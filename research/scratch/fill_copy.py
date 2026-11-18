"""Does the fill-in network COPY as often as a human does, when what it could copy is in plain sight? (NOTEBOOK 11-17,
"g2".) The validation charts as in training (the human's own style and easier chart), a share of half bars hidden at
random, one rhythm drawn for each hidden half bar from the network's chances (style once). Then, among hidden half bars
whose would-be source is VISIBLE and not empty, how often the draw equals the source - against how often the human's
own half bar does at the very same places. Calibrated = the two agree. Sources:
  bar before     the half bar one bar earlier (2 half bars back)
  bar after      the half bar one bar later, where the bar before is hidden
  earlier twin   the earlier half bar that sounds most alike - the network is handed a pointer to it
  later twin     a LATER half bar whose sound-alike this one is, where this one's own earlier twin is hidden or absent -
                 no pointer: the network has to find it by ear
  python research/scratch/fill_copy.py <network> [share ...]"""
import sys, os, pickle
sys.path[:0] = ["src", "research/scratch"]
os.environ.setdefault("GUIDE", "1")
NAME = sys.argv[1]; SHARES = [float(a) for a in sys.argv[2:]] or [0.15, 0.5, 0.85, 0.97]; sys.argv = sys.argv[:2]
import numpy as np, torch
import fill2, fill, fine_lib, bars
from fill import MASK, CTX, V
fine_lib.use(("val",)); rows = pickle.load(open(f"{fill.DATA}/val.pkl", "rb")); fill.prepare(rows)
rows = [r for r in rows if 32 <= len(r["tok"]) <= CTX]; EMPTY = fill.tok_of[0]; pop = bars.pop; S16 = sum(1 << k for k in (3, 9, 15, 21))
m = fill.load(NAME); m.feat.tabulate(fill.dev)
print(f"{len(rows)} validation charts, the network {NAME}, conditions as in training; per source: human's own half bar equals it -> the network's draw equals it (places)")
for s in (SHARES[:1] if fill.LTR else SHARES):
    g = np.random.default_rng(0); hide = [g.random(len(r["tok"])) < s for r in rows]; toks = [r["tok"] if fill.LTR else np.where(h, MASK, r["tok"]) for r, h in zip(rows, hide)]; draws = []
    if fill.LTR: hide = [np.zeros(len(r["tok"]), bool) for r in rows]        # a left-to-right network: every half bar is drawn from the human's chart before it; all earlier sources are in view
    for b in range(0, len(rows), 64):
        lp = fill2.scores(m, rows[b:b + 64], toks[b:b + 64], [0] * len(rows[b:b + 64]))
        draws += [(lp[j, :len(r["tok"])] + g.gumbel(size=(len(r["tok"]), V))).argmax(1) for j, r in enumerate(rows[b:b + 64])]
    C = {k: np.zeros(3) for k in ("bar before", "bar after", "earlier twin", "later twin")}; n16 = np.zeros(2); nst = np.zeros(2)
    BANDS = ((1, 5), (6, 9), (10, 13), (14, 19)); STRONG = {b: np.zeros(3) for b in BANDS}
    for r, h, d in zip(rows, hide, draws):
        t = r["tok"]; n = len(t); i = np.arange(n); tw = np.asarray(r["twin"]); real = (h | fill.LTR) & (t > 0)        # hidden places that hold a human half bar of the stock
        src = lambda j, extra=True: real & (j >= 0) & (j < n) & extra & ~h[np.clip(j, 0, n - 1)] & (t[np.clip(j, 0, n - 1)] > 0) & (t[np.clip(j, 0, n - 1)] != EMPTY)
        later = np.full(n, -1); later[tw[tw >= 0]] = i[tw >= 0]                                             # a later half bar that names this one as its sound-alike
        for k, j, on in (("bar before", i - 2, src(i - 2)), ("bar after", i + 2, src(i + 2, h[np.clip(i - 2, 0, n - 1)] | (i < 2))),
                         ("earlier twin", tw, src(tw)), ("later twin", later, src(later, (tw < 0) | h[np.clip(tw, 0, n - 1)]))):
            jj = np.clip(j, 0, n - 1)[on]; C[k] += [(t[on] == t[jj]).sum(), (d[on] == t[jj]).sum(), on.sum()]
        a = np.asarray(r["alike"]).reshape(n, -1)[:, 0] if np.ndim(r["alike"]) else np.full(n, r["alike"]); band = next(b for b in BANDS if b[0] <= int(r["meter"]) <= b[1])
        on = src(tw) & (a >= 0.9); jj = np.clip(tw, 0, n - 1)[on]; STRONG[band] += [(t[on] == t[jj]).sum(), (d[on] == t[jj]).sum(), on.sum()]     # 11-17: earlier twins that sound strongly alike, by level band
        if r["slot"] == 3:
            n16 += [pop(fill.vp[t[real]] & S16).sum(), pop(fill.vp[d[real]] & S16).sum()]; nst += [pop(fill.vp[t[real]]).sum(), pop(fill.vp[d[real]]).sum()]
    print(("  written left to right, the human's chart before it in view: " if fill.LTR else f"  {s:4.0%} hidden: ") + " | ".join(f"{k} {100 * a / max(c, 1):4.1f}% -> {100 * b / max(c, 1):4.1f}% ({int(c)})" for k, (a, b, c) in C.items() if not (fill.LTR and k in ("bar after", "later twin")))
          + f" | Hard charts: steps per human step {nst[1] / nst[0]:.2f}, on 16th lines {100 * n16[0] / nst[0]:.1f}% -> {100 * n16[1] / nst[1]:.1f}%", flush=True)
    print("  earlier twin sounding strongly alike (0.9+), by level band: " + " | ".join(f"{a}-{b} {100 * x / max(c, 1):4.1f}% -> {100 * y / max(c, 1):4.1f}% ({int(c)})" for (a, b), (x, y, c) in STRONG.items()), flush=True)
