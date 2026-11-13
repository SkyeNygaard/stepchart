"""Collect the handful of numbers the generator needs into runs/meta.json, so generating a chart needs no training data.
  python src/meta.py <timing model name> <arrow model name>
Everything here is measured on training/validation songs only."""
import collections, json, pathlib, pickle, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from chart import tempo_map

S = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] != "test" and abs(s["lag"]) <= 7]
placer, arrows = sys.argv[1], sys.argv[2]

# typical steps per second for each chart family and difficulty
nps = {st: [float(np.median([c["nps"] for s in S if s["style"] == st for c in s["charts"] if c["slot"] == k] or [1.0])) for k in range(6)]
       for st in ("ddr_ac", "ddr_cs", "itg", "community")}

# difficulty number from steps per second, fitted on arcade DDR releases that use the modern 1-19 scale
modern = {6335, 9611, 901, 9777, 9778, 1112, 1185, 9609, 9604, 5208}
xy = np.array([(np.log(c["nps"]), c["meter"]) for s in S if s["pack"] in modern for c in s["charts"] if 0 < c["meter"] <= 19])
meter_fit = np.polyfit(xy[:, 0], xy[:, 1], 2).tolist()


def grid_stats(shift, double_below):
    """Compare the tracked grid with the human grid on steady-tempo songs. Returns signed offsets (ms) and tempo ratios."""
    off, ratio = [], []
    for s in S:
        c = s["charts"][0]
        f = pathlib.Path(f"data/beats/{s['id']}.npz")
        if c["n_bpm_changes"] or c["n_stops"] or not f.exists():
            continue
        b = np.load(f)
        if len(b["beats"]) < 16:
            continue
        g, info = tempo_map(b["beats"], b["downbeats"], shift=shift, double_below=double_below)
        p_h, t0 = np.polyfit(c["beat"].astype(float), c["t"].astype(float) + s["lag"] / 100, 1)
        n = np.arange(int(np.ceil((5 - t0) / p_h)), int((s["seconds"] - 5 - t0) / p_h))
        mine = g.beat_at(t0 + n * p_h)
        off.append(float(np.median(mine - np.round(mine))) * 60 / info["bpm"] * 1000); ratio.append(60 / p_h / info["bpm"])
    return np.array(off), np.array(ratio)


off, ratio = grid_stats(0.0, 0.0)
same = np.abs(ratio - 1) < 0.02
shift = float(np.median(off[same & (np.abs(off) < 60)])) / 1000      # seconds to add so tracked beat lines sit on human beat lines
best = max((float((np.abs(grid_stats(shift, d)[1] - 1) < 0.02).mean()), -d) for d in (0, 80, 90, 100, 105, 110, 120))
double_below = -best[1]

thr = json.load(open(f"runs/{placer}/eval_val.json"))["thresholds"]
meta = {"placer": placer, "arrows": arrows, "nps": nps, "meter_fit": meter_fit, "thresholds": thr,
        "grid_shift": shift, "double_below": double_below, "tempo_agreement_train_val": best[0]}
json.dump(meta, open("runs/meta.json", "w"), indent=1)
print(json.dumps(meta, indent=1))
