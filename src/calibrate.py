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
    if is3:        # v3: told the chart's level number, pack and steps per second, as the generator will be
        from place3 import load_model as load3, predict3, condition
        model, ck3 = load3(placer, dev)
        run = lambda s, c, mel, beat: predict3(model, mel, beat, c["slot"], STYLES[s["style"]], dev, *condition(s, c, "told", ck3.get("level_key", "meter")))
    else:
        model, _ = load_model(placer, dev)
        typ = typical_nps()
        run = lambda s, c, mel, beat: predict(model, mel, beat, c["slot"], STYLES[s["style"]], typ[(s["style"], c["slot"])], dev)
    cand = {k: [] for k in range(5)}       # per difficulty: (strength, class) of every candidate step
    human = np.zeros((5, 3))               # per difficulty: human step counts per class
    used = 0
    for s in [s for s in index() if s["split"] == "val" and usable(s) and pathlib.Path(f"data/beats/{s['id']}.npz").exists()][:limit]:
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
    # ... and one chart for every level 1-19. Each level is written as the named difficulty that most often carries it in
    # arcade DDR on the modern scale (1-4 Beginner, 5-7 Easy, 8-10 Medium, 11-17 Hard, 18-19 Challenge).
    seen = {}
    for s in S:
        if s["pack"] in MODERN:
            for c in s["charts"]:
                if c["slot"] < 5 and 1 <= c["meter"] <= 19:
                    seen.setdefault(c["meter"], []).append(c["slot"])
    level_slots = {str(lv): int(np.bincount(seen[lv], minlength=5).argmax()) for lv in range(1, 20)}
    # typical steps per second of each level in those releases: what the generator asks for. Without it the model follows
    # the audio, and a sparse slow song came out at 1.5 steps/s when level 13 was asked for (a real 13 has about 4.3).
    dens = {}
    for s in S:
        if s["pack"] in MODERN:
            for c in s["charts"]:
                if c["slot"] < 5 and 1 <= c["meter"] <= 19:
                    dens.setdefault(c["meter"], []).append(c["nps"])
    level_nps = {str(lv): round(float(np.median(dens[lv])), 3) for lv in range(1, 20)}
    from arrows import chart_arrays
    sty = {k: [] for k in range(5)}
    for s in S:
        if s["pack"] in MODERN:
            for c in s["charts"]:
                if c["slot"] < 5:
                    a = chart_arrays(c); sty[c["slot"]].append((a["jump_share"], a["hold_share"]))
    arrow_style = {str(k): [round(float(x), 4) for x in np.median(np.array(v), 0)] for k, v in sty.items()}
    meta = {"placer": placer, "arrows": arrows, "nps": nps, "meter_fit": np.polyfit(xy[:, 0], xy[:, 1], 2).tolist(),
            "pack": 9604, "levels": list(range(1, 20)), "level_slots": level_slots, "level_nps": level_nps,
            "class_thresholds": {str(k): v for k, v in thr.items()}, "calibration_songs": used,
            # How jump- and hold-heavy each difficulty's charts are in arcade DDR on the modern scale (medians). The arrow
            # model (a3 on) is told these, which replaced an earlier fudge that nudged jump scores directly.
            "arrow_style": arrow_style, "jump_bias": 0.0}
    json.dump(meta, open("runs/meta.json", "w"), indent=1)
    print("wrote runs/meta.json")
