"""Capacity check for the freeze gaps (craft_checks.py): the arrow model ALONE, on the human charts' own step times.
Do its freezes run over the next steps more often than the human's, and does drawing the length closer to the
likeliest one (arrow_steps hold_temp) fix it?   python hold_check.py [charts=160] [cpu|mps]"""
import sys, json, math, numpy as np, torch
sys.path.insert(0, "src")
import arrows
from arrows import Charts, load_model, write_arrows_many, step_audio, dur_beats
n = int(sys.argv[1]) if len(sys.argv) > 1 else 160; dev = torch.device(sys.argv[2] if len(sys.argv) > 2 else "cpu")
meta = json.load(open("runs/meta.json")); model = load_model(meta["arrows"], dev); va = Charts("val", augment=False)
rng = np.random.default_rng(0); pick = [va.items[i] for i in rng.permutation(len(va.items))[:n]]
band = lambda slot: min(slot, 3)                                  # Beginner, Easy, Medium, Hard and up
def measure(t, beat, state, length, R):
    for i in np.flatnonzero((state == 2).any(1)):
        e = beat[i] + length[i].max(); later = beat[i + 1:]
        if length[i].max() <= 0 or not len(later): continue
        nxt = np.flatnonzero(later >= e - 1e-3); te = np.interp(e, beat, t)
        R["gap"].append(float(later[0] - beat[i])); R["inside"].append(int(((later > beat[i] + 1e-3) & (later < e - 1e-3)).sum())); R["beats"].append(float(length[i].max())); R["sec"].append(float(te - t[i]))
        R["air"].append(float(t[i + 1 + nxt[0]] - te) if len(nxt) and e <= beat[-1] else np.nan)
    R["share"].append(float((state == 2).any(1).mean()))
new = lambda: [{k: [] for k in ("inside", "beats", "sec", "air", "share", "gap")} for _ in range(4)]
H = new()
for arr, slot, style, lognps in pick:
    measure(arr["t"], arr["beat"], arr["state"], np.where(arr["dur"] >= 0, np.vectorize(dur_beats)(np.maximum(arr["dur"], 0)), 0.0), H[band(slot)])
def ours(temp=1.0):
    O = new(); charts = []
    for j, (arr, slot, style, lognps) in enumerate(pick):
        aud = step_audio(np.load(f"data/feat/{arr['song']}.npy", mmap_mode="r"), np.round(arr["t"] * 100).astype(int) + arr["lag"])
        charts.append(dict(t=arr["t"], beat=arr["beat"], slot=slot, style=style, nps=math.exp(lognps), audio=aud, pack=arr["pack"], meter=arr["meter"], seed=j, sty=(10 * arr["jump_share"], 10 * arr["hold_share"], 1)))
    for k in range(0, len(charts), 40):                           # 40 charts per pass through the network
        for (arr, slot, *_), out in zip(pick[k:k + 40], write_arrows_many(model, charts[k:k + 40], dev, hold_temp=temp)):
            b = np.array([x[0] for x in out]); measure(np.interp(b, arr["beat"], arr["t"]), b, np.array([x[1] for x in out]), np.array([x[2] for x in out]), O[band(slot)])
    return O
def show(label, R):
    print(f"  {label:34s} " + " | ".join(f"{np.mean(np.array(r['inside']) > 0):4.0%}, {np.median(r['beats']):.2f} beats, {np.median(r['sec']):.2f} s, mean {np.mean(r['beats']):.2f}, air<0.15s {np.nanmean(np.array(r['air']) < 0.15):4.0%}, next step: typical {np.median(r['gap']):.2f} beats away, under half a beat {np.mean(np.array(r['gap']) < 0.49):4.0%}, longer than to the next step {np.mean(np.array(r['beats']) > np.array(r['gap']) + 1e-3):4.0%}, steps with a freeze {np.mean(r['share']):5.1%} ({len(r['beats'])})" for r in R), flush=True)
print(f"{n} validation charts, arrow model {meta['arrows']} alone on the human step times. Per group (Beginner | Easy | Medium | Hard and up): freezes with another step inside, typical length, mean length, share followed by a step within 0.15 s of the end, share of steps starting a freeze (freezes counted)")
show("human", H)
for T in (1.0, 0.7, 0.5, 0.3): show(f"model, length draw {T}", ours(T))     # (taking the 10% label smoothing back out as well moved these by 0-5 points; dropped)
