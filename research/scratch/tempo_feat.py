"""Idea 32, first look: can simple things heard in the song say whether the tracked tempo should be doubled (or halved)
to match the tempo a human charter chose? One row per stored song with a steady human tempo: the tracked tempo (no
doubling rule), the human one, and a pulse profile - how strong the sound starts are on the tracked grid's quarter,
8th, 16th and 32nd lines, overall and in the low (kick) and high (hi-hat) bands. Saved to tempo_feat.npz."""
import sys, pickle, pathlib, numpy as np
sys.path.insert(0, "src")
import chart
songs = [s for s in pickle.load(open("data/index.pkl", "rb")) if abs(s["lag"]) <= 7 and s["lag_z"] >= 2.5 and not s["charts"][0]["n_bpm_changes"] and not s["charts"][0]["n_stops"]
         and pathlib.Path(f"data/beats/{s['id']}.npz").exists() and pathlib.Path(f"data/feat/{s['id']}.npy").exists()]
chart.jumped = lambda g, z, t0, p, info: (g, info)
def profile(o, t0, period):
    z = (o - o.mean()) / (o.std() + 1e-6); out = []
    for frac in (0, 0.5, 0.25, 0.75, 0.125, 0.375, 0.625, 0.875):
        x = (t0 + (np.arange(int(len(z) / 100 / period) - 2) + frac) * period) * 100; x = x[(x >= 1) & (x < len(z) - 2)].astype(int)
        out.append(np.maximum.reduce([z[x - 1], z[x], z[x + 1]]).mean() if len(x) else 0.0)
    return [out[0], out[1], (out[2] + out[3]) / 2, np.mean(out[4:])]
rows, ids = [], []
for n, s in enumerate(songs):
    b = np.load(f"data/beats/{s['id']}.npz")
    if len(b["beats"]) < 16: continue
    mel = np.asarray(np.load(f"data/feat/{s['id']}.npy", mmap_mode="r"), np.float32); o = chart.onset_strength(mel)
    g, info = chart.tempo_map(b["beats"], b["downbeats"], onset=o, double_below=0.0)
    if not info["steady"]: continue
    c = s["charts"][0]; hb = 60 / np.polyfit(c["beat"].astype(float), c["t"].astype(float), 1)[0]; period = 60 / info["bpm"]; t0 = float(g.time_at(0))
    pk = (o - o.mean()) / (o.std() + 1e-6); peaks = ((pk[1:-1] > 1.0) & (pk[1:-1] >= pk[:-2]) & (pk[1:-1] > pk[2:])).sum() / (len(o) / 100) * period
    rows.append([info["bpm"], hb, peaks, *profile(o, t0, period), *profile(chart.onset_strength(mel[:, :12]), t0, period), *profile(chart.onset_strength(mel[:, 50:]), t0, period),
                 max(len(c["t"]) for c in s["charts"]) / s["seconds"], {"ddr_ac": 0, "community": 1, "itg": 2, "pop": 3}.get(s["style"], 4)]); ids.append((s["id"], s["style"], s["split"]))
    if n % 500 == 0: print(n, "of", len(songs), flush=True)
np.savez(pathlib.Path(sys.argv[0]).with_suffix(".npz"), X=np.array(rows, np.float32), ids=np.array(ids))
print(len(rows), "songs saved")
