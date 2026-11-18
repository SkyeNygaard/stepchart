"""The rhythm networks of train_sound.py WRITING BY THEMSELVES: every validation song's charts, easiest first, each level
built on the network's own easier chart and its own earlier half bars (nothing of the human chart is shown, only its bar
lines, level and release) - as the generator chains them, without the generator's rules. Against the human charts:
  agree    overlap of its steps with the human's, position by position (1.0 = the same chart)
  exact    half bars whose rhythm is exactly the human's
  steps    steps written per human step
  judge    a detector on the bar-rhythm measures (bars.describe): 0.5 = cannot tell its charts from human ones
The teacher-forced score of train_sound.py asks "given the human's chart so far, the next half bar"; this asks what a
whole chart comes out like.
  fine     a merged network (train_fine.py): it hears the song itself, from data/bars24hf, and no timing network
  python research/scratch/free_run.py <device> <name>:<base|plus|only|blind|fine> [...] [songs=120] [seeds=2] [draw=1.0]
  draw: below 1 the network keeps closer to the rhythms it finds likely (the control for fill.py's surest-first ways)"""
import sys, pickle, numpy as np, torch
sys.path[:0] = ["src", "research/scratch"]
import bars, halfbar, fine_lib
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold
dev = torch.device(sys.argv[1]); opt = dict(a.split("=") for a in sys.argv[2:] if "=" in a); names = [a for a in sys.argv[2:] if "=" not in a]
bars.DATA, bars.CTX = "data/bars24hs", 128; SC = bars.SCALE.copy()
rows = pickle.load(open("data/bars24hs/val.pkl", "rb")); twins = pickle.load(open("data/bars24hs/sound_twins.pkl", "rb"))
ok = lambda r: np.mean(np.asarray(r["pat"]) >= 0) > 0.9 and len(r["pat"]) >= 32
songs = sorted({r["song"] for r in rows}); good = [s for s in songs if all(ok(r) for r in rows if r["song"] == s)]; keep = good[::max(1, len(good) // int(opt.get("songs", 120)))][:int(opt.get("songs", 120))]
R = [r for r in rows if r["song"] in set(keep)]; bars.link(R, 24); FULL = [r["feats"] for r in R]
for r in R: r["twin"], r["alike"] = twins[(r["song"], r["slot"], int(r["meter"]), int(r["b0"]), len(r["pat"]))]
key = lambda r: (r["song"], r["slot"], int(r["meter"]), int(r["b0"]), len(r["pat"])); build0 = bars.build
FINE = {key(r): r["feats"] for r in pickle.load(open("data/bars24hf/val.pkl", "rb"))} if any(a.endswith(":fine") for a in names) else {}
meter = np.array([int(r["meter"]) for r in R]); human = [np.asarray(r["pat"]) for r in R]; slot = np.array([r["slot"] for r in R]); group = np.array([r["song"] for r in R]); n = len(R)
Dh = np.array([halfbar.describe48(halfbar.whole(h), 48) for h in human]); pop = bars.pop
print(f"{n} validation charts of {len(keep)} songs; human charts: steps per bar {Dh[:, 5].mean():.2f}, bars filled by the 4 favourite rhythms {Dh[:, 8].mean():.1f}%, a bar the same as the one before {100 * Dh[:, 0].mean():.1f}%")

def chain(model, ck, seed):
    by = {}; out = {}; rng = np.random.default_rng(seed)
    for r in R: by.setdefault(r["song"], []).append(r)
    todo = {s: sorted(by[s], key=lambda r: r["meter"]) for s in keep}
    for s in keep:
        code = int(rng.choice(bars.NSTYLE, p=ck["styles"]["share"])) + 1
        for r in by[s]: r["code"] = code
    for depth in range(max(len(v) for v in todo.values())):
        batch = [todo[s][depth] for s in keep if len(todo[s]) > depth]; charts = []
        for r in batch:
            prev = todo[r["song"]][depth - 1] if depth else None
            charts.append(dict(r, guide=1.5, below=np.zeros_like(r["below"]) if prev is None else bars.below_feats(out[id(prev)], prev["b0"], prev["meter"], len(r["pat"]), r["b0"], 24)))
        for r, g in zip(batch, bars.write_rhythms(model, ck, charts, dev, float(opt.get("draw", 1.0)), seed=seed)): out[id(r)] = np.asarray(g, np.int64)
    return [out[id(r)] for r in R]

for spec in names:
    name, mode = spec.split(":")
    for r, f in zip(R, FULL): r["feats"] = FINE[key(r)] if mode == "fine" else f[..., :3] if mode == "base" else f[..., 3:] if mode == "only" else np.zeros_like(f[..., :3]) if mode == "blind" else f
    bars.build = build0
    if mode == "fine": fine_lib.use(("val",))                     # (sets bars.build and bars.SCALE)
    else: bars.SCALE = {"base": SC[:3], "blind": SC[:3], "plus": np.r_[SC[:3], np.ones(24, np.float32)], "only": np.ones(24, np.float32)}[mode].astype(np.float32)
    model, ck = bars.load_model(name, dev); res = []
    if mode == "fine": model.feat.tabulate(dev)
    for seed in range(1, 1 + int(opt.get("seeds", 2))):
        G = chain(model, ck, seed); Dg = np.array([halfbar.describe48(halfbar.whole(g), 48) for g in G])
        agree = np.mean([2 * pop(h[h >= 0] & g[h >= 0]).sum() / max(pop(h[h >= 0]).sum() + pop(g[h >= 0]).sum(), 1) for h, g in zip(human, G)])
        exact = np.mean([np.mean(g[h >= 0] == h[h >= 0]) for h, g in zip(human, G)]); steps = np.median([pop(g[h >= 0]).sum() / max(pop(h[h >= 0]).sum(), 1) for h, g in zip(human, G)])
        X = np.concatenate([np.column_stack([Dh, slot]), np.column_stack([Dg, slot])]); y = np.r_[np.zeros(n), np.ones(n)]; p = np.zeros(2 * n)
        for a, b in GroupKFold(5).split(X, y, np.r_[group, group]):
            p[b] = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06, max_leaf_nodes=8, l2_regularization=1.0, random_state=0).fit(X[a], y[a]).predict_proba(X[b])[:, 1]
        hit = np.array([pop(h[h >= 0] & g[h >= 0]).sum() for h, g in zip(human, G)]); nh = np.array([pop(h[h >= 0]).sum() for h in human]); ng = np.array([pop(g[h >= 0]).sum() for h, g in zip(human, G)])
        band = [np.median((ng / np.maximum(nh, 1))[(meter >= a) & (meter <= b)]) for a, b in ((1, 5), (6, 9), (10, 13), (14, 19))]      # where it writes too few or too many
        res.append((agree, 100 * exact, steps, roc_auc_score(y, p), Dg[:, 5].mean(), Dg[:, 8].mean(), 100 * Dg[:, 0].mean(), np.mean(hit / np.maximum(ng, 1)), np.mean(hit / np.maximum(nh, 1)), *band))
    m = np.mean(res, 0); sp = np.ptp(np.array(res), 0)
    print(f"  {spec:16s} agree {m[0]:.3f} (seeds differ by {sp[0]:.3f}) | exact half bars {m[1]:.1f}% | steps per human step {m[2]:.2f} | judge {m[3]:.3f} ({sp[3]:.3f}) | steps per bar {m[4]:.2f}, favourites {m[5]:.1f}%, same as the bar before {m[6]:.1f}% | of its steps, on a human step {m[7]:.3f}; of the human's steps, written {m[8]:.3f} | steps per human step at levels 1-5 / 6-9 / 10-13 / 14+: {m[9]:.2f} / {m[10]:.2f} / {m[11]:.2f} / {m[12]:.2f}", flush=True)
