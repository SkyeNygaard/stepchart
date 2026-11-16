"""Arrow changes in isolation: the arrow model writes arrows onto the human charts' own steps (validation songs that have separated instruments),
each setting alone; a judge then tries to tell our arrows from the human's on the critic's arrow measures. python arrow_bench.py [max charts]"""
import sys, json, math, pathlib, pickle
import numpy as np, torch
sys.path.insert(0, "src")
from arrows import Charts, write_arrows_many, step_audio, load_model
from flow import critique
import stems_study
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
meta = json.load(open("runs/meta.json")); dev = torch.device("mps"); model = load_model(meta["arrows"], dev)
items = [x for x in Charts("val", augment=False).items if x[1] >= 1 and len(x[0]["t"]) >= 60 and pathlib.Path(f"data/hear/stems/{x[0]['song']}.npy").exists()]
pick = [items[i] for i in np.random.default_rng(0).permutation(len(items))[: int(sys.argv[1]) if len(sys.argv) > 1 else 400]]
auds, insts = [], []
for arr, *_ in pick:
    fr = np.round(arr["t"] * 100).astype(int) + arr["lag"]; auds.append(step_audio(np.load(f"data/feat/{arr['song']}.npy", mmap_mode="r"), fr))
    f = stems_study.onset_flags(np.load(f"data/hear/stems/{arr['song']}.npy", mmap_mode="r")); f = f[np.clip(fr, 0, len(f) - 1)]; insts.append(np.stack([~f[:, 0], f[:, 3] & ~f[:, 0]], 1))
base = dict(jump_bias=meta.get("jump_bias", 0.0), jack_bias=meta.get("jack_bias", 0.0), mirror=meta.get("echo_mirror", 0.0), copy=meta.get("echo_copy", 0.0))
H = []
for (arr, slot, style, lognps), aud in zip(pick, auds):
    h = critique(arr["t"], arr["beat"], arr["state"], aud); h["jumps, % of steps"] = 100 * arr["jump_share"]; H.append(h)
arrowish = lambda k: any(w in k for w in ("arrows", "double", "crossed", "twisted", "same-panel", "jump", "foot", "holds", "back-and-forth", "four different", "jumps and freezes", "panel"))
keys = [k for k in sorted(H[0]) if arrowish(k) and "bars per chart" not in k and "in between" not in k]
song = np.array([arr["song"] for arr, *_ in pick]); slots = np.array([x[1] for x in pick])
show = ["repeated-rhythm bars with identical arrows, %", "repeated-rhythm bars with mirrored arrows, %", "repeated-rhythm bars: jumps and freezes on the same steps, %", "bar sounds like an earlier bar: identical arrows, %",
        "holds, % of steps", "jumps, % of steps", "bars that open with a jump, %", "crossed-leg steps per 100", "fast same-panel repeats per 100", "left foot's share of steps, %"]
print(f"{len(pick)} validation charts ({len(set(song))} songs); judge on {len(keys)} arrow measures")
print(f"{'setting':34s} judge | " + " | ".join(k[:22] for k in show))
print(f"{'human':34s}   -   | " + " | ".join(f"{np.nanmean([h.get(k, np.nan) for h in H]):22.2f}" for k in show))
for name, kw in (("as now", {}), ("+ jumps/freezes return (0.12, 0.5)", dict(shape=(0.12, 0.5))), ("+ jump on bar start 0.4", dict(down_jump=0.4)),
                 ("+ instruments", dict(inst=(0.6, -1.0, 0.6, -0.25, 0.25))), ("+ instruments, freezes only", dict(inst=(0.6, 0.0, 0.6, -0.25, 0.0))), ("+ all three", dict(shape=(0.12, 0.5), down_jump=0.4, inst=(0.6, -1.0, 0.6, -0.25, 0.25)))):
    outs = write_arrows_many(model, [dict(t=arr["t"], beat=arr["beat"], slot=slot, style=style, nps=math.exp(lognps), audio=aud, pack=arr["pack"], meter=arr["meter"], seed=j,
                                          sty=(10 * arr["jump_share"], 10 * arr["hold_share"], 1), inst=ins) for j, ((arr, slot, style, lognps), aud, ins) in enumerate(zip(pick, auds, insts))], dev, **dict(base, **kw))
    O = []
    for (arr, slot, style, lognps), aud, out in zip(pick, auds, outs):
        ob = np.array([b for b, _, _ in out]); st = np.array([x for _, x, _ in out])
        o = critique(np.interp(ob, arr["beat"], arr["t"]), ob, st, aud if len(out) == len(arr["t"]) else None); o["jumps, % of steps"] = 100 * float(((st > 0).sum(1) >= 2).mean()); O.append(o)
    X = np.array([[r.get(k, np.nan) for k in keys] + [s] for rows in (H, O) for r, s in zip(rows, slots)], float); y = np.r_[np.zeros(len(H)), np.ones(len(O))]; g = np.r_[song, song]; a = []
    for seed in range(4):
        us = sorted(set(song)); fold = dict(zip(us, np.random.default_rng(seed).integers(0, 5, len(us)))); f = np.array([fold[s] for s in g]); p = np.zeros(len(y))
        for k in range(5):
            p[f == k] = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06, max_leaf_nodes=8, l2_regularization=1.0, random_state=seed).fit(X[f != k], y[f != k]).predict_proba(X[f == k])[:, 1]
        a.append(roc_auc_score(y, p))
    print(f"{name:34s} {np.mean(a):.3f} | " + " | ".join(f"{np.nanmean([o.get(k, np.nan) for o in O]):22.2f}" for k in show), flush=True)
