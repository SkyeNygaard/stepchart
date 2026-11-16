"""When is the tracked tempo half (or double) the human charter's? Steady human charts, development songs only. CPU."""
import sys, pickle, numpy as np
sys.path.insert(0, "src")
from chart import tempo_map
from packs import POP_PACKS
ALL = [s for s in pickle.load(open("data/index.pkl", "rb")) if abs(s["lag"]) <= 7 and s["lag_z"] >= 2.5 and s["split"] != "test"]
rows = []
for s in ALL:
    c = s["charts"][0]
    if c["n_bpm_changes"] or c["n_stops"]: continue
    try: b = np.load(f"data/beats/{s['id']}.npz")
    except FileNotFoundError: continue
    if len(b["beats"]) < 16: continue
    g, info = tempo_map(b["beats"], b["downbeats"], double_below=0.0)
    p_h = np.polyfit(c["beat"].astype(float), c["t"].astype(float), 1)[0]
    rows.append((info["bpm"], 60 / p_h, s["style"], s["pack"] in POP_PACKS))
bpm = np.array([r[0] for r in rows]); hum = np.array([r[1] for r in rows]); style = np.array([r[2] for r in rows]); pop = np.array([r[3] for r in rows])
ratio = hum / bpm; kind = np.where(np.abs(ratio - 1) < 0.03, 1, np.where(np.abs(ratio - 2) < 0.06, 2, np.where(np.abs(ratio - 0.5) < 0.015, 0, -1)))
print(len(rows), "steady songs; human tempo = ours:", f"{np.mean(kind == 1):.1%}", "| human is double:", f"{np.mean(kind == 2):.1%}", "| human is half:", f"{np.mean(kind == 0):.1%}", "| other:", f"{np.mean(kind == -1):.1%}")
for name, m in (("all", np.ones(len(rows), bool)), ("official DDR", style == "ddr_ac"), ("pop packs", pop)):
    print(f"\n{name} ({m.sum()} songs). By our tracked tempo: songs | human same | human double | human half")
    edges = [0, 70, 80, 90, 100, 110, 120, 140, 160, 180, 200, 400]
    for a, b_ in zip(edges[:-1], edges[1:]):
        k = m & (bpm >= a) & (bpm < b_)
        if k.sum(): print(f"   {a:3d}-{b_:3d} bpm: {k.sum():5d} | {np.mean(kind[k] == 1):5.1%} | {np.mean(kind[k] == 2):5.1%} | {np.mean(kind[k] == 0):5.1%}")
    for thr in (0, 80, 90, 95, 100, 105, 110, 115, 120):
        ours = np.where(bpm < thr, 2 * bpm, bpm); print(f"   double below {thr:3d}: same tempo as the human on {np.mean(np.abs(hum[m] / ours[m] - 1) < 0.03):.1%}", end=";")
    print()
    print("   human tempos: ", " ".join(f"{q:.0f}" for q in np.percentile(hum[m], [1, 5, 25, 50, 75, 95, 99])), "(1st, 5th, 25th, 50th, 75th, 95th, 99th percentile)")
