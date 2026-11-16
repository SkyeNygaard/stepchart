"""A jump that also starts a freeze: 14-16% of human jumps, 7% of ours in the pipeline. Is that the arrow model or the
wiring? Arrow model alone on human step times (each chart's own shares asked for), 200 validation arcade charts."""
import sys, json, math, numpy as np
sys.path.insert(0, "src")
from arrows import Charts, load_model, write_arrows_many, step_audio
meta = json.load(open("runs/meta.json")); model = load_model(meta["arrows"], "cpu"); va = Charts("val", augment=False)
items = [x for x in va.items if x[1] < 5 and x[2] == 0 and len(x[0]["t"]) >= 60]; pick = [items[i] for i in np.random.default_rng(0).permutation(len(items))[:200]]
charts = [dict(t=a["t"], beat=a["beat"], slot=slot, style=style, nps=math.exp(lognps), audio=step_audio(np.load(f"data/feat/{a['song']}.npy", mmap_mode="r"), np.round(a["t"] * 100).astype(int) + a["lag"]),
               pack=a["pack"], meter=a["meter"], seed=j, sty=(10 * a["jump_share"], 10 * a["hold_share"], 1)) for j, (a, slot, style, lognps) in enumerate(pick)]
def stats(S):
    S = np.asarray(S); j = (S > 0).sum(1) >= 2; f = (S == 2).any(1); return j.sum(), (j & f).sum(), ((S == 2).sum(1) >= 2).sum(), f.sum(), len(S)
def show(label, rows, slots):
    for nm, ok in (("Beginner-Medium", slots < 3), ("Hard-Challenge", slots >= 3)):
        v = np.array([r for r, k in zip(rows, ok) if k]).sum(0); print(f"  {label:34s} {nm:16s} jumps {v[0] / v[4]:.1%} of steps | of jumps, with a freeze {v[1] / v[0]:.1%}, two freezes at once {v[2] / v[0]:.1%} | freezes {v[3] / v[4]:.1%} of steps, of which in a jump {v[1] / v[3]:.1%}", flush=True)
slots = np.array([s for _, s, *_ in pick]); show("human", [stats(a["state"]) for a, *_ in pick], slots)
kw = dict(jack_bias=meta["jack_bias"], mirror=meta["echo_mirror"], copy=meta["echo_copy"], down_jump=meta["down_jump"], shape=tuple(meta["echo_shape"]), hold_model=dict(np.load("runs/h1.npz")))
for label, jb in (("model alone, jump nudge 0.1 (in use)", meta["jump_bias"]), ("model alone, no jump nudge", 0.0)):
    out = []
    for k in range(0, len(charts), 50): out += write_arrows_many(model, charts[k:k + 50], "cpu", jump_bias=jb, **kw)
    show(label, [stats([st for _, st, _ in o]) for o in out], slots)
