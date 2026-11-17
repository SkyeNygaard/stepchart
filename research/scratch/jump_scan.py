"""False alarms of chart.jump(): songs whose HUMAN chart has one steady tempo and no stops cannot have a jump (as far as
their charter heard). How many get one from us? python jump_scan.py <dev|test> [max songs]"""
import sys, pickle, pathlib, numpy as np
sys.path.insert(0, "src")
from chart import tempo_map, onset_strength
which, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 400
ALL = [s for s in pickle.load(open("data/index.pkl", "rb")) if abs(s["lag"]) <= 7 and s["lag_z"] >= 2.5 and not s["charts"][0]["n_bpm_changes"] and not s["charts"][0]["n_stops"]]
songs = [s for s in ALL if (s["split"] == "test") == (which == "test") and pathlib.Path(f"data/beats/{s['id']}.npz").exists() and pathlib.Path(f"data/feat/{s['id']}.npy").exists()]
rng = np.random.default_rng(0); songs = [songs[i] for i in rng.permutation(len(songs))[:n]]; hits, steady = [], 0
for s in songs:
    b = np.load(f"data/beats/{s['id']}.npz")
    if len(b["beats"]) < 16: continue
    g, info = tempo_map(b["beats"], b["downbeats"], onset=onset_strength(np.load(f"data/feat/{s['id']}.npy", mmap_mode="r"))); steady += info["steady"]
    if info.get("jump"):
        c = s["charts"][0]; p_h, t0 = np.polyfit(c["beat"].astype(float), c["t"].astype(float) + s["lag"] / 100, 1)
        hits.append((s["id"], s["style"], info["jump"], round(float(s["seconds"])), round(60 / p_h, 1), info["bpm"]))
print(f"{which}: {len(songs)} songs with a steady human chart; we call {steady} steady; a jump found in {len(hits)} ({len(hits) / max(steady, 1):.1%})")
for h in hits: print("  ", h)
