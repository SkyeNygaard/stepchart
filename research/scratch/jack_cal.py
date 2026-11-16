"""With the freeze-length model in place, where should the same-panel-repeat dial and the bar-start-jump dial sit?
Arrow model alone on the human step times of validation charts, generator's settings, several (jack_bias, down_jump).
python jack_cal.py [charts=160] "jack,down" ..."""
import sys, json, math, numpy as np
sys.path.insert(0, "src")
from arrows import Charts, load_model, write_arrows_many, step_audio
from flow import critique
n = int(sys.argv[1]); sets = [tuple(float(x) for x in a.split(",")) for a in sys.argv[2:]]
meta = json.load(open("runs/meta.json")); model = load_model(meta["arrows"], "cpu"); va = Charts("val", augment=False)
items = [x for x in va.items if 1 <= x[1] <= 4 and len(x[0]["t"]) >= 60 and x[2] == 0]; pick = [items[i] for i in np.random.default_rng(0).permutation(len(items))[:n]]
auds = [step_audio(np.load(f"data/feat/{a['song']}.npy", mmap_mode="r"), np.round(a["t"] * 100).astype(int) + a["lag"]) for a, *_ in pick]
charts = [dict(t=a["t"], beat=a["beat"], slot=slot, style=style, nps=math.exp(lognps), audio=aud, pack=a["pack"], meter=a["meter"], seed=j, sty=(10 * a["jump_share"], 10 * a["hold_share"], 1)) for j, ((a, slot, style, lognps), aud) in enumerate(zip(pick, auds))]
K = ["fast same-panel repeats per 100", "bars that open with a jump, %", "jumps on the first beat of a bar, % of jumps", "back-and-forth between two panels (A-B-A), % of steps", "four different panels in four steps, %", "fast double steps per 100 steps", "crossed-leg steps per 100"]
grp = lambda slot: slot >= 3
def table(label, rows):
    print(f"  {label:26s} " + " || ".join(" | ".join(f"{np.nanmean([r[k] for r, g in rows if g == G]):5.1f}" for k in K) for G in (False, True)), flush=True)
print(f"{len(pick)} validation charts (arcade family). Easy-Medium || Hard-Challenge: " + " | ".join(k[:22] for k in K))
table("human", [(critique(a["t"], a["beat"], a["state"], aud), grp(slot)) for (a, slot, *_), aud in zip(pick, auds)])
for jack, down in sets:
    out = []
    for k in range(0, len(charts), 50):
        out += write_arrows_many(model, charts[k:k + 50], "cpu", jump_bias=meta["jump_bias"], jack_bias=jack, mirror=meta["echo_mirror"], copy=meta["echo_copy"], down_jump=down, shape=tuple(meta["echo_shape"]), hold_model=dict(np.load("runs/h1.npz")))
    rows = []
    for (a, slot, *_), aud, o in zip(pick, auds, out):
        ob = np.array([b for b, _, _ in o]); st = np.array([x for _, x, _ in o]); rows.append((critique(np.interp(ob, a["beat"], a["t"]), ob, st, aud if len(o) == len(a["t"]) else None), grp(slot)))
    table(f"jack {jack:g}, bar-start jump {down:g}", rows)
