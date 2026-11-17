"""The TIMING network alone on the rhythm-only harness of free_run.py (NOTEBOOK 11-17, "rhythm stage against the timing
network alone"): the same 382 validation charts, human grids, chart extent and measures as the top row ("base": the
rhythm network s_base given the timing network's opinion). The timing network's chance of a step at each of the 24
positions of a half bar (stored with the data, for the chart's own level) turned into steps with no network after it:
  count   the positions it is surest of, as many as the human chart has (it is TOLD the count - the 0.789 of 11-15)
  level   the same, as many as a training chart of that level typically has per half bar (what the generator can know)
  draw    each position drawn on its own at the network's chance (its own judgment, no count told)
  half    every position where the chance is 0.5 or more
and, for the same measures beside them, base itself (the rhythm network, chained as free_run.py chains it).
These are stand-ins for the generator's step-by-step chooser (which also remembers its earlier choices and is moved to
each level's typical density); the generator comparison is queue86.
  python research/scratch/timing_alone.py [dev=cpu] [seeds=2] [base=s_base]"""
import sys, pickle, numpy as np
sys.path[:0] = ["src", "research/scratch"]
import bars, halfbar
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold
opt = dict(a.split("=") for a in sys.argv[1:] if "=" in a); SEEDS = int(opt.get("seeds", 2))
bars.DATA, bars.CTX = "data/bars24hs", 128; SC = bars.SCALE.copy(); P = 24
rows = pickle.load(open("data/bars24hs/val.pkl", "rb")); twins = pickle.load(open("data/bars24hs/sound_twins.pkl", "rb"))
ok = lambda r: np.mean(np.asarray(r["pat"]) >= 0) > 0.9 and len(r["pat"]) >= 32                      # free_run.py's charts and songs
songs = sorted({r["song"] for r in rows}); good = [s for s in songs if all(ok(r) for r in rows if r["song"] == s)]; keep = good[::max(1, len(good) // 120)][:120]
R = [r for r in rows if r["song"] in set(keep)]; bars.link(R, P)
for r in R: r["twin"], r["alike"] = twins[(r["song"], r["slot"], int(r["meter"]), int(r["b0"]), len(r["pat"]))]
human = [np.asarray(r["pat"]) for r in R]; slot = np.array([r["slot"] for r in R]); meter = np.array([int(r["meter"]) for r in R]); group = np.array([r["song"] for r in R]); n = len(R); pop = bars.pop
Dh = np.array([halfbar.describe48(halfbar.whole(h), 48) for h in human])
S16 = sum(1 << k for k in (3, 9, 15, 21)); OFF = sum(1 << k for k in range(P) if k % 3); BANDS = ((1, 5), (6, 9), (10, 13), (14, 19)); BIT = 1 << np.arange(P)
chance = [1 / (1 + np.exp(-np.asarray(r["feats"][..., 0], np.float64))) for r in R]                   # [half bars, 24] for the chart's level


TYP = {}
def typical(meter):
    if not TYP:                                                     # steps per half bar of the training charts, by level (data/bars24hf: the same charts, no sound stored)
        per = {}
        for r in pickle.load(open("data/bars24hf/train.pkl", "rb")):
            h = np.asarray(r["pat"]); per.setdefault(int(r["meter"]), []).append(pop(h[h >= 0]).sum() / max((h >= 0).sum(), 1))
        TYP.update({k: float(np.median(v)) for k, v in per.items()})
    return TYP[meter]


def timing(how, seed):
    g = np.random.default_rng(seed); out = []
    for r, p, h in zip(R, chance, human):
        if how in ("count", "level"):
            k = int(pop(h[h >= 0]).sum()) if how == "count" else int(round(typical(int(r["meter"])) * (h >= 0).sum())); on = np.zeros(p.size, bool); on[np.argsort(-p.ravel(), kind="stable")[:k]] = True; on = on.reshape(p.shape)
        else:
            on = g.random(p.shape) < p if how == "draw" else p >= 0.5
        out.append((on * BIT).sum(1).astype(np.int64))
    return out


def base(name, seed, M={}):
    import torch
    dev = torch.device(opt.get("dev", "cpu"))
    if not M:
        for r in R: r["feats"] = r["feats"][..., :3]
        bars.SCALE = SC[:3].astype(np.float32); M["m"], M["ck"] = bars.load_model(name, dev)
    by = {}; out = {}; rng = np.random.default_rng(seed)
    for r in R: by.setdefault(r["song"], []).append(r)
    todo = {s: sorted(by[s], key=lambda r: r["meter"]) for s in keep}
    for s in keep:
        code = int(rng.choice(bars.NSTYLE, p=M["ck"]["styles"]["share"])) + 1
        for r in by[s]: r["code"] = code
    for depth in range(max(len(v) for v in todo.values())):
        batch = [todo[s][depth] for s in keep if len(todo[s]) > depth]; charts = []
        for r in batch:
            prev = todo[r["song"]][depth - 1] if depth else None
            charts.append(dict(r, guide=1.5, below=np.zeros_like(r["below"]) if prev is None else bars.below_feats(out[id(prev)], prev["b0"], prev["meter"], len(r["pat"]), r["b0"], P)))
        for r, w in zip(batch, bars.write_rhythms(M["m"], M["ck"], charts, dev, 1.0, seed=seed)): out[id(r)] = np.asarray(w, np.int64)
    return [out[id(r)] for r in R]


def measures(G):
    Dg = np.array([halfbar.describe48(halfbar.whole(np.where(h >= 0, x, -1)), 48) for h, x in zip(human, G)])
    hit = np.array([pop(h[h >= 0] & x[h >= 0]).sum() for h, x in zip(human, G)]); nh = np.array([pop(h[h >= 0]).sum() for h in human]); ng = np.array([pop(x[h >= 0]).sum() for h, x in zip(human, G)])
    X = np.concatenate([np.column_stack([Dh, slot]), np.column_stack([Dg, slot])]); y = np.r_[np.zeros(n), np.ones(n)]; pr = np.zeros(2 * n)
    for a, b in GroupKFold(5).split(X, y, np.r_[group, group]):
        pr[b] = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06, max_leaf_nodes=8, l2_regularization=1.0, random_state=0).fit(X[a], y[a]).predict_proba(X[b])[:, 1]
    num = den = 0
    for x, r, h in zip(G, R, human):
        t = r["twin"]; on = (t >= 0) & (h >= 0) & (h[np.maximum(t, 0)] >= 0); num += (x[on] == x[t[on]]).sum(); den += on.sum()
    band = lambda a, b: (meter >= a) & (meter <= b)
    share = lambda xs, bits, sel: 100 * sum(pop(x[h >= 0] & bits).sum() for x, h, s in zip(xs, human, sel) if s) / max(sum(pop(x[h >= 0]).sum() for x, h, s in zip(xs, human, sel) if s), 1)
    return dict(agree=np.mean(2 * hit / np.maximum(nh + ng, 1)), prec=np.mean(hit / np.maximum(ng, 1)), rec=np.mean(hit / np.maximum(nh, 1)), exact=100 * np.mean([np.mean(x[h >= 0] == h[h >= 0]) for h, x in zip(human, G)]),
                steps=[np.median((ng / np.maximum(nh, 1))[band(a, b)]) for a, b in BANDS], judge=roc_auc_score(y, pr), perbar=Dg[:, 5].mean(), fav=Dg[:, 8].mean(), same=100 * Dg[:, 0].mean(),
                alike=100 * num / max(den, 1), s16=[share(G, S16, band(a, b)) for a, b in BANDS], off=[share(G, OFF, band(a, b)) for a, b in BANDS])


H = measures(human)
print(f"{n} validation charts of {len(keep)} songs. Human: steps per bar {H['perbar']:.2f}, favourites {H['fav']:.1f}%, a bar as the one before {H['same']:.1f}%, a half bar as its sound-alike {H['alike']:.1f}%, "
      f"16ths by band {' / '.join(f'{v:.1f}' for v in H['s16'])}%, off the 16th grid {' / '.join(f'{v:.1f}' for v in H['off'])}%", flush=True)
for name, write in [(f"rhythm network ({opt.get('base', 's_base')})", lambda s: base(opt.get("base", "s_base"), s))] * ("base" in opt or "nobase" not in sys.argv) + [("timing alone, told the count", lambda s: timing("count", s)), ("timing alone, count for the level", lambda s: timing("level", s)), ("timing alone, own draw", lambda s: timing("draw", s)), ("timing alone, chance 0.5 or more", lambda s: timing("half", s))]:
    res = [measures(write(seed)) for seed in range(1, 1 + SEEDS)]; m = {k: np.mean([x[k] for x in res], 0) for k in res[0]}; sp = np.ptp([x["agree"] for x in res]); sj = np.ptp([x["judge"] for x in res])
    print(f"  {name:34s} agree {m['agree']:.3f} ({sp:.3f}) of ours on a human step {m['prec']:.3f}, of the human's written {m['rec']:.3f} | exact {m['exact']:.1f}% | steps per human step by band {' / '.join(f'{v:.2f}' for v in m['steps'])} | "
          f"judge {m['judge']:.3f} ({sj:.3f}) | steps per bar {m['perbar']:.2f}, favourites {m['fav']:.1f}%, a bar as the one before {m['same']:.1f}%, as its sound-alike {m['alike']:.1f}% | "
          f"16ths {' / '.join(f'{v:.1f}' for v in m['s16'])}% | off the 16th grid {' / '.join(f'{v:.1f}' for v in m['off'])}%", flush=True)
