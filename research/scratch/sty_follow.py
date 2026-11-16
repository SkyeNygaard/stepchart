"""Does the arrow model write the share of jumps and freezes it is asked for? Model alone on human step times of 200
validation charts, asked for (a) each human chart's own shares, (b) the difficulty's average (what the generator does now)."""
import sys, json, math, numpy as np
sys.path.insert(0, "src")
from arrows import Charts, load_model, write_arrows_many, step_audio
n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
meta = json.load(open("runs/meta.json")); model = load_model(meta["arrows"], "cpu"); va = Charts("val", augment=False)
rng = np.random.default_rng(0); pick = [va.items[i] for i in rng.permutation(len(va.items))[:n] if va.items[i][1] < 5]
kw = dict(jump_bias=meta["jump_bias"], jack_bias=meta["jack_bias"], mirror=meta["echo_mirror"], copy=meta["echo_copy"], down_jump=meta["down_jump"], shape=tuple(meta["echo_shape"]), hold_model=dict(np.load("runs/h1.npz")))
def run(ask):
    charts = []
    for j, (arr, slot, style, lognps) in enumerate(pick):
        aud = step_audio(np.load(f"data/feat/{arr['song']}.npy", mmap_mode="r"), np.round(arr["t"] * 100).astype(int) + arr["lag"]); js, hs = ask(arr, slot)
        charts.append(dict(t=arr["t"], beat=arr["beat"], slot=slot, style=style, nps=math.exp(lognps), audio=aud, pack=arr["pack"], meter=arr["meter"], seed=j, sty=(10 * js, 10 * hs, 1)))
    out = []
    for k in range(0, len(charts), 50): out += write_arrows_many(model, charts[k:k + 50], "cpu", **kw)
    return np.array([(np.mean([sum(v > 0 for v in st) > 1 for _, st, _ in o]), np.mean([2 in st for _, st, _ in o])) for o in out])
H = np.array([(a["jump_share"], a["hold_share"]) for a, *_ in pick])
own = run(lambda a, s: (a["jump_share"], a["hold_share"])); avg = run(lambda a, s: meta["arrow_style"][str(s)])
f = lambda x: f"mean {x.mean():.3f}, spread (std) {x.std():.3f}, 10th-90th percentile {np.percentile(x, 10):.3f}-{np.percentile(x, 90):.3f}"
for k, nm in ((0, "jumps"), (1, "freezes")):
    print(f"{nm}: human charts {f(H[:, k])}")
    print(f"   asked for the chart's own share: written {f(own[:, k])}; link asked-written {np.corrcoef(H[:, k], own[:, k])[0, 1]:+.2f}; written per asked (slope) {np.polyfit(H[:, k], own[:, k], 1)[0]:.2f}")
    print(f"   asked for the difficulty's average: written {f(avg[:, k])}")
