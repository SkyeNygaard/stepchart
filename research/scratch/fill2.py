"""More ways of writing a chart with the fill-in network of fill.py - no retraining, the trained network as it is
(NOTEBOOK 11-17, "Frontier", options A and E). Scored exactly as fill.py scores (its chain, charts and measures).
  prop<N>     N passes; which draws are kept is itself drawn, in proportion to how likely the network found them:
              between "at random" (rand) and "surest first" (conf)
  mg<N>       N passes, surest first with a noise that fades from pass to pass (the published recipe, MaskGIT, noise 4.5)
  rev<P>      REVISION: the left-to-right network's chart (f1s, as free_run.py writes it) is the draft; the fill-in
              network scores every half bar of it with all the others in view, the P% it finds least likely are hidden
              again and settled anew (8 passes, at random); done twice
  rnd<P>      the control for rev: the same, but the P% hidden are chosen at random
  <shape>_<noise>_<N>   N passes, surest first with a noise of that size on "how sure": fade = large at first, none at the
              end (mg16 is fade_4.5_16: loose early, strict late); grow = none at first, large at the end (the surest
              sections first, the rest more freely); flat = the same throughout
  e<shape>_<noise>_<N>  the same, but "how sure" is how sure the network is of the HALF BAR (how narrow its chances are there),
              whatever rhythm was drawn. Ordering by the draw's own likelihood keeps likely rhythms and throws rare ones back
              (a cooler draw in disguise: occasional 16th notes vanish); ordering by the place draws every rhythm at its true rate
  write       for a network trained with LTR=1 (hears the whole song, writes left to right): one half bar a pass, in order
  sweep_<percent>_<K>   REVISION with nothing ranked: written at random over 32 passes, then K sweeps, each hiding a random
              <percent> of the half bars again and drawing them anew with the rest of the chart in view
  python research/scratch/fill2.py <fill-in network> <way> [...] [songs=120] [seeds=2] [panel=val|valx]"""
import sys, math, os
sys.path[:0] = ["src", "research/scratch"]
import numpy as np, torch, bars
sys.argv, ARGV = [sys.argv[0], "eval", sys.argv[1]] + sys.argv[2:], sys.argv
import fill
from fill import run, pack_rows, MASK, V, CTX, P, dev
AR = {}; plain_decode = fill.decode; OTHER = torch.tensor([bars.OTHER])
GUIDE = float(os.environ.get("GUIDE", 1.5))      # how many times the style counts (1 = as trained, one pass less; the generator dropped 1.5 on 11-17)


def scores(m, rs, tk, a0, guide=None):
    """Log-chance of every rhythm at every half bar of the windows, the style counting `guide` times [B, CTX, V]. A chart
    that carries "allowed" (per half bar, a number: bit k = position k may be used) gets no rhythm with a step elsewhere."""
    guide = GUIDE if guide is None else guide
    with torch.no_grad():
        told = run(m, pack_rows(rs, tk, a0)); lg = told if guide == 1 else (lambda plain: plain + guide * (told - plain))(run(m, pack_rows(rs, tk, a0, code=[0] * len(rs))))
    lp = torch.log_softmax(lg.cpu().double().index_fill(2, OTHER, -1e9), -1).numpy()
    for j, (r, a) in enumerate(zip(rs, a0)):
        if r.get("allowed") is not None:
            ok = r["allowed"][a:a + CTX]; lp[j, :len(ok)][(fill.vp[None, :] & ~ok[:, None]) != 0] = -np.inf
    return lp


def settle(m, rows, toks, N, pick, g, at=None):
    """Every hidden half bar of toks settled in N passes; pick(k, N, sure, g, doubt) -> the order in which this pass's
    draws are kept (an equal share is kept per pass). sure: how likely the network found each DRAW; doubt: how unsure it
    is of each half bar whatever was drawn (the spread of its chances over all rhythms, in nats)."""
    segs = [(i, a) for i, r in enumerate(rows) for a in range(0, len(r["tok"]), CTX) if at is None or a == at]     # at: only the windows starting there
    for b in range(0, len(segs), 64):
        sg = segs[b:b + 64]; rs = [rows[i] for i, _ in sg]; a0 = [a for _, a in sg]; n = [min(len(r["tok"]) - a, CTX) for r, a in zip(rs, a0)]
        for k in range(N):
            lp = scores(m, rs, [toks[i] for i, _ in sg], a0)
            for j, ((i, a), nn_) in enumerate(zip(sg, n)):
                hid = np.flatnonzero(toks[i][a:a + nn_] == MASK)
                if not len(hid): continue
                draw = (lp[j, hid] + g.gumbel(size=(len(hid), V))).argmax(1); take = int(math.ceil(len(hid) / (N - k)))
                q = lp[j, hid]; doubt = -(np.exp(q) * np.where(np.isfinite(q), q, 0.0)).sum(1)
                keep = pick(k, N, lp[j, hid, draw], g, doubt)[:take]; toks[i][a + hid[keep]] = draw[keep]
            if all((toks[i][a:a + nn_] != MASK).all() for (i, a), nn_ in zip(sg, n)): break     # nothing left hidden in this batch
    return toks


def decode(m, rows, way, seed):
    order, num = (way.rstrip("0123456789"), int(way[len(way.rstrip("0123456789")):] or 0)) if "_" not in way else (way, 0); g = np.random.default_rng(seed)
    blank = lambda: [np.full(len(r["tok"]), MASK, np.int64) for r in rows]
    if order == "prop":
        return [fill.vp[t] for t in settle(m, rows, blank(), num, lambda k, N, sure, g, *_: np.argsort(-(sure + g.gumbel(size=len(sure)))), g)]
    if order == "mg":
        return [fill.vp[t] for t in settle(m, rows, blank(), num, lambda k, N, sure, g, *_: np.argsort(-(sure + 4.5 * (1 - (k + 1) / N) * g.gumbel(size=len(sure)))), g)]
    if way == "write":                                          # a left-to-right network (fill.LTR): one half bar a pass, leftmost first - each draw exact
        toks = blank()
        for a in range(0, max(len(r["tok"]) for r in rows), CTX):     # window after window, so that a window's first half bar follows the last one written (until 11-17 4:05 pm, in parallel)
            toks = settle(m, rows, toks, CTX, lambda k, N, sure, g, *_: np.arange(len(sure)), g, at=a)
        return [fill.vp[t] for t in toks]
    if way.startswith("sweep_"):                                 # sweep_<percent>_<K>: at random over 32 passes, then K times a random <percent> hidden again and drawn anew
        pct, K = (int(x) for x in way.split("_")[1:]); anyhow = lambda k, N, sure, g, *_: g.permutation(len(sure)); toks = settle(m, rows, blank(), 32, anyhow, g)
        for _ in range(K):
            for t in toks: t[g.random(len(t)) < pct / 100] = MASK
            toks = settle(m, rows, toks, 1, anyhow, g)
        return [fill.vp[t] for t in toks]
    if way.count("_") == 2:
        shape, tau, N = way.split("_"); tau, N = float(tau), int(N); by_place = shape.startswith("e"); shape = shape[1:] if by_place else shape
        size = {"fade": lambda k: 1 - (k + 1) / N, "grow": lambda k: k / N, "flat": lambda k: 1.0}[shape]      # e...: order by how sure the network is of the PLACE, not of the draw
        return [fill.vp[t] for t in settle(m, rows, blank(), N, lambda k, N_, sure, g, doubt: np.argsort(-((-doubt if by_place else sure) + tau * size(k) * g.gumbel(size=len(sure)))), g)]
    if order in ("rev", "rnd"):
        if not AR:                                              # the left-to-right network, once
            bars.CTX = 128; AR["m"], AR["ck"] = bars.load_model("f1s", dev); AR["m"].feat.tabulate(dev)
        draft = bars.write_rhythms(AR["m"], AR["ck"], [dict(c, guide=1.5, feats=c["idx"][:, None, None].repeat(P, 1)) for c in rows], dev, seed=seed)
        toks = [np.array([fill.tok_of.get(int(x), 0) for x in d], np.int64) for d in draft]
        segs = [(i, a) for i, r in enumerate(rows) for a in range(0, len(r["tok"]), CTX)]
        for _ in range(2):
            like = [np.zeros(len(t)) for t in toks]
            if order == "rev":                                  # each half bar's chance given all the others: four passes, a quarter hidden in each
                for q in range(4):
                    for b in range(0, len(segs), 64):
                        sg = segs[b:b + 64]; rs = [rows[i] for i, _ in sg]; a0 = [a for _, a in sg]
                        lp = scores(m, rs, [np.where(np.arange(len(toks[i])) % 4 == q, MASK, toks[i]) for i, _ in sg], a0)
                        for j, (i, a) in enumerate(sg):
                            pos = np.arange(a, min(a + CTX, len(toks[i]))); pos = pos[pos % 4 == q]; like[i][pos] = lp[j, pos - a, toks[i][pos]]
            else:
                like = [g.random(len(t)) for t in toks]
            for t, l in zip(toks, like):
                t[np.argsort(l)[:int(round(len(t) * num / 100))]] = MASK
            toks = settle(m, rows, toks, 8, lambda k, N, sure, g, *_: g.permutation(len(sure)), g)
        return [fill.vp[t] for t in toks]
    return plain_decode(m, rows, way, seed, guide=GUIDE)       # (until 11-17 2:50 pm this passed no guide: once / rand / conf / ltr ran with the style counted 1.5 times whatever GUIDE said)


if __name__ == "__main__":
    fill.decode = decode; opt = dict(a.split("=") for a in ARGV[2:] if "=" in a)
    fill.evaluate(ARGV[1], [a for a in ARGV[2:] if "=" not in a], int(opt.get("songs", 120)), int(opt.get("seeds", 2)), opt.get("panel", "val"))
