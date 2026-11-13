"""Collect the handful of numbers the generator needs into runs/meta.json, so generating a chart needs no training data.
  python src/meta.py <timing model name> <arrow model name>     writes runs/meta.json
  python src/meta.py grid                                        only reports how good the tempo grid is, on test songs
Calibration uses training/validation songs only; the test report uses test songs only."""
import json, pathlib, pickle, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from chart import tempo_map, onset_strength

ALL = [s for s in pickle.load(open("data/index.pkl", "rb")) if abs(s["lag"]) <= 7 and s["lag_z"] >= 2.5]
DEV = [s for s in ALL if s["split"] != "test"]
MODERN = {6335, 9611, 901, 9777, 9778, 1112, 1185, 9609, 9604, 5208}     # arcade DDR releases on the modern 1-19 scale


def grid_stats(songs, shift, double_below, use_onsets=False):
    """Compare the tracked grid with the human grid on steady-tempo songs.
    Per song: signed offset of beat lines (ms), human tempo / our tempo, bar-start disagreement (beats), worst drift (beats), judged steady."""
    rows = []
    for s in songs:
        c = s["charts"][0]
        if c["n_bpm_changes"] or c["n_stops"]:
            continue
        b = np.load(f"data/beats/{s['id']}.npz")
        if len(b["beats"]) < 16:
            rows.append((999.0, 0.0, -1, 99.0, False)); continue
        onset = onset_strength(np.load(f"data/feat/{s['id']}.npy", mmap_mode="r")) if use_onsets else None
        g, info = tempo_map(b["beats"], b["downbeats"], shift=shift, double_below=double_below, onset=onset)
        p_h, t0 = np.polyfit(c["beat"].astype(float), c["t"].astype(float) + s["lag"] / 100, 1)
        n = np.arange(int(np.ceil((5 - t0) / p_h)), int((s["seconds"] - 5 - t0) / p_h))
        mine = g.beat_at(t0 + n * p_h)
        bar = int(np.bincount((np.round(mine).astype(int) - n) % 4, minlength=4).argmax())
        rows.append((float(np.median(mine - np.round(mine))) * 60 / info["bpm"] * 1000, 60 / p_h / info["bpm"], bar,
                     float(np.abs(mine - mine[0] - (n - n[0])).max()), info["steady"]))
    return np.array(rows, dtype=float)


def calibrate():
    r = grid_stats(DEV, 0.0, 0.0)
    same = np.abs(r[:, 1] - 1) < 0.02
    # a negative offset means our beat lines come late, so the grid must move earlier by that much
    shift = float(np.median(r[same & (np.abs(r[:, 0]) < 60), 0])) / 1000
    scores = {d: float((np.abs(grid_stats(DEV, shift, d)[:, 1] - 1) < 0.02).mean()) for d in (0, 80, 90, 100, 105, 110, 120)}
    return shift, max(scores, key=lambda d: (scores[d], -d)), scores


def report(songs, shift, double_below, label, use_onsets=True):
    r = grid_stats(songs, shift, double_below, use_onsets)
    same = np.abs(r[:, 1] - 1) < 0.02
    on = np.abs(r[:, 0]) < 20
    good = same & on & (r[:, 3] < 0.25)
    out = {"songs": len(r), "beat_lines_within_10ms_given_same_tempo": float((np.abs(r[same, 0]) < 10).mean()), "judged_steady": float(r[:, 4].mean()), "same_tempo": float(same.mean()),
           "double_or_half_tempo": float(((np.abs(r[:, 1] - 2) < 0.04) | (np.abs(r[:, 1] - 0.5) < 0.01)).mean()),
           "beat_lines_within_20ms_given_same_tempo": float(on[same].mean()), "bars_right_given_same_tempo": float((r[same, 2] == 0).mean()),
           "fully_usable_grid": float(good.mean()), "fully_usable_grid_and_bars_right": float((good & (r[:, 2] == 0)).mean())}
    print(label, json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    shift, double_below, scores = calibrate()
    print("calibration on train+val: shift", round(shift * 1000, 1), "ms; tempo agreement by 'double below' setting:", {k: round(v, 3) for k, v in scores.items()})
    T = [s for s in ALL if s["split"] == "test"]
    report(T, shift, double_below, "TEST songs, grid from the beat tracker alone:", use_onsets=False)
    test = report(T, shift, double_below, "TEST songs, grid fine-positioned on the audio (what the generator uses):")
    report([s for s in T if s["lag"] == 0], shift, double_below, "  same, only songs whose chart needed no sync correction (no circularity):")
    if sys.argv[1] != "grid":
        placer, arrows = sys.argv[1], sys.argv[2]
        nps = {st: [float(np.median([c["nps"] for s in DEV if s["style"] == st for c in s["charts"] if c["slot"] == k] or [1.0])) for k in range(6)]
               for st in ("ddr_ac", "ddr_cs", "itg", "community")}
        xy = np.array([(np.log(c["nps"]), c["meter"]) for s in DEV if s["pack"] in MODERN for c in s["charts"] if 0 < c["meter"] <= 19])
        meta = {"placer": placer, "arrows": arrows, "nps": nps, "meter_fit": np.polyfit(xy[:, 0], xy[:, 1], 2).tolist(),
                "thresholds": json.load(open(f"runs/{placer}/eval_val_typical.json"))["thresholds_density"],
                "grid_shift": shift, "double_below": double_below, "grid_test_report": test}
        json.dump(meta, open("runs/meta.json", "w"), indent=1)
        print("wrote runs/meta.json")
