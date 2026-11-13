"""Set the generator's dials on validation songs and write runs/meta.json.

  python src/calibrate.py <timing model> <arrow model>

For each difficulty it picks three thresholds - for steps on the beat, half-way between beats, and anything finer -
such that the model writes as many steps of each kind as the human charts of those songs contain. One shared threshold
would favour on-beat steps (they are individually the surest), and charts came out with too few off-beat steps.
Only validation songs whose derived tempo grid agrees with the human chart's grid are used, because the three kinds are
defined by the grid."""
import json, pathlib, pickle, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np, torch
from place import index, usable, song_inputs, predict, peaks, typical_nps, load_model, STYLES, FPS
from chart import tempo_map, onset_strength, rhythm_class

MODERN = {6335, 9611, 901, 9777, 9778, 1112, 1185, 9609, 9604, 5208}     # arcade DDR releases on the modern 1-19 scale

if __name__ == "__main__":
    placer, arrows = sys.argv[1], sys.argv[2]
    dev = torch.device(sys.argv[3] if len(sys.argv) > 3 else "mps")
    limit = int(sys.argv[4]) if len(sys.argv) > 4 else 10 ** 9          # for a quick dry run on a few songs
    is3 = "n_packs" in torch.load(f"runs/{placer}/best.pt", map_location="cpu")
    if is3:        # v3: told the chart's level number and pack, as the generator will be
        from place3 import load_model as load3, predict3, condition
        model, _ = load3(placer, dev)
        run = lambda s, c, mel, beat: predict3(model, mel, beat, c["slot"], STYLES[s["style"]], dev, *condition(s, c, "level"))
    else:
        model, _ = load_model(placer, dev)
        typ = typical_nps()
        run = lambda s, c, mel, beat: predict(model, mel, beat, c["slot"], STYLES[s["style"]], typ[(s["style"], c["slot"])], dev)
    cand = {k: [] for k in range(5)}       # per difficulty: (strength, class) of every candidate step
    human = np.zeros((5, 3))               # per difficulty: human step counts per class
    used = 0
    for s in [s for s in index() if s["split"] == "val" and usable(s)][:limit]:
        c0 = max(s["charts"], key=lambda c: c["is_step"].sum())
        if c0["n_bpm_changes"] or c0["n_stops"]:
            continue
        mel, beat = song_inputs(s)
        b = np.load(f"data/beats/{s['id']}.npz")
        grid, info = tempo_map(b["beats"], b["downbeats"], onset=onset_strength(mel))
        on_beat = c0["t"][c0["is_step"] & (np.abs(c0["beat"] - np.round(c0["beat"])) < 1e-3)] + s["lag"] / 100
        pos = grid.beat_at(on_beat)
        if abs(info["bpm"] / c0["bpm_max"] - 1) > 0.02 or np.median(np.abs(pos - np.round(pos))) > 0.08:
            continue                        # our grid disagrees with the human's: no use for this purpose
        used += 1
        for c in s["charts"]:
            if c["slot"] > 4:
                continue
            if is3 and not 1 <= c["meter"] <= 25:
                continue
            prob = run(s, c, mel, beat)
            idx, st = peaks(prob, 0.05)
            cand[c["slot"]].append(np.stack([st, rhythm_class(grid.beat_at(idx / FPS))], 1))
            human[c["slot"]] += np.bincount(rhythm_class(c["beat"][c["is_step"]]), minlength=3)
    grid_t = np.arange(0.1, 0.95, 0.0125)            # never go below 0.1: do not write steps the model finds very unlikely
    thr = {}
    for k in range(5):
        cs = np.concatenate(cand[k])
        thr[k] = []
        for cls in range(3):
            if human[k, cls] < 0.01 * human[k].sum():
                thr[k].append(2.0)          # humans practically never write this kind at this difficulty: switch it off
                continue
            st = cs[cs[:, 1] == cls, 0]
            thr[k].append(float(grid_t[int(np.argmin([abs((st >= t).sum() - human[k, cls]) for t in grid_t]))]))
    names = ["Beginner", "Easy", "Medium", "Hard", "Challenge"]
    print(f"{used} validation songs with a matching grid")
    print(f"{'difficulty':10s}  thresholds (on-beat, off-beat, finer)   human mix of the three kinds")
    for k in range(5):
        print(f"{names[k]:10s}  {thr[k][0]:.3f}  {thr[k][1]:.3f}  {thr[k][2]:.3f}              " + "  ".join(f"{x:.2f}" for x in human[k] / human[k].sum()))
    S = [s for s in index() if s["split"] != "test" and usable(s)]
    nps = {st: [float(np.median([c["nps"] for s in S if s["style"] == st for c in s["charts"] if c["slot"] == k] or [1.0])) for k in range(6)] for st in STYLES}
    xy = np.array([(np.log(c["nps"]), c["meter"]) for s in S if s["pack"] in MODERN for c in s["charts"] if 0 < c["meter"] <= 19])
    # what the generator asks a v3 model for by default: the style of DDR A3 (the largest arcade release on the modern
    # 1-19 scale) and that release's typical level for each difficulty
    a3 = [[c["meter"] for s in S if s["pack"] == 9604 for c in s["charts"] if c["slot"] == k and c["meter"] > 0] for k in range(5)]
    meta = {"placer": placer, "arrows": arrows, "nps": nps, "meter_fit": np.polyfit(xy[:, 0], xy[:, 1], 2).tolist(),
            "pack": 9604, "levels": [int(np.median(x)) for x in a3],
            "class_thresholds": {str(k): v for k, v in thr.items()}, "calibration_songs": used,
            # Jump rate: writing from its own output the arrow model uses fewer jumps than humans (5% vs 7% of steps on
            # generated step times). +0.2 on two-panel choices was checked on validation songs with endtoend.py 40 val.
            "jump_bias": 0.2}
    json.dump(meta, open("runs/meta.json", "w"), indent=1)
    print("wrote runs/meta.json")
