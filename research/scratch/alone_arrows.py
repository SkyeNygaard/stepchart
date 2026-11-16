"""Capacity check for the arrow gaps the whole pipeline shows (jumps squeezed into fast runs, crossed legs, fast
same-panel repeats ...): the arrow model ALONE on the human charts' own step times, every critic measure, human against
model. A gap that is already here is the model's; one that is not comes from the rhythm or the wiring.
  python alone_arrows.py [charts=160] [cpu|mps]"""
import sys, json, math, numpy as np, torch
sys.path.insert(0, "src")
from arrows import Charts, load_model, write_arrows_many, step_audio
from flow import critique
n = int(sys.argv[1]) if len(sys.argv) > 1 else 160; dev = torch.device(sys.argv[2] if len(sys.argv) > 2 else "cpu")
meta = json.load(open("runs/meta.json")); model = load_model(meta["arrows"], dev); va = Charts("val", augment=False)
rng = np.random.default_rng(0); pick = [va.items[i] for i in rng.permutation(len(va.items))[:n]]; charts = []
for j, (arr, slot, style, lognps) in enumerate(pick):
    arr["aud"] = step_audio(np.load(f"data/feat/{arr['song']}.npy", mmap_mode="r"), np.round(arr["t"] * 100).astype(int) + arr["lag"])
    charts.append(dict(t=arr["t"], beat=arr["beat"], slot=slot, style=style, nps=math.exp(lognps), audio=arr["aud"], pack=arr["pack"], meter=arr["meter"], seed=j, sty=(10 * arr["jump_share"], 10 * arr["hold_share"], 1)))
def run(**kw):
    out = []
    for k in range(0, n, 40):
        for (arr, *_), o in zip(pick[k:k + 40], write_arrows_many(model, charts[k:k + 40], dev, **kw)):
            b = np.array([x[0] for x in o]); keep = np.isin(np.round(arr["beat"] * 48), np.round(b * 48))
            out.append(critique(np.interp(b, arr["beat"], arr["t"]), b, np.array([x[1] for x in o]), arr["aud"][keep] if keep.sum() == len(b) else arr["aud"][:len(b)]))
    return out
H = [critique(arr["t"], arr["beat"], arr["state"], arr["aud"]) for arr, *_ in pick]; hard = np.array([slot >= 3 for _, slot, *_ in pick])
full = dict(jump_bias=meta["jump_bias"], jack_bias=meta["jack_bias"], mirror=meta["echo_mirror"], down_jump=meta["down_jump"], shape=tuple(meta["echo_shape"]))
V = {"model alone": run(), "with the generator's arrow settings": run(**full)} if "each" not in sys.argv else {k: run(**{k: v}) for k, v in full.items()}
keys = [k for k in H[0] if any(w in k for w in ("double", "crossed", "twisted", "same-panel", "jump", "foot", "holds", "back-and-forth", "four different", "identical", "mirrored", "freezes"))]
print(f"{n} validation charts ({hard.sum()} Hard-Challenge). Mean per chart: human | " + " | ".join(V))
for name, m in (("Beginner-Medium", ~hard), ("Hard-Challenge", hard)):
    print(" ", name)
    for k in keys:
        f = lambda R: np.nanmean([float(r.get(k, np.nan)) for r, ok in zip(R, m) if ok])
        print(f"    {k[:62]:62s} {f(H):6.1f} | " + " | ".join(f"{f(R):6.1f}" for R in V.values()))
