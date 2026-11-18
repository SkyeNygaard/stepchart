"""How much do human charts use 32nds and 64ths, and where? (NOTEBOOK 11-17, "Plan: how much do human charts use 32nds and
64ths"; Skye: "Slow BPM songs just are way too easy, and its because they cap at 16th notes".) Every human chart in
data/index.pkl (train + val), each step's place in its beat: on the 12-a-beat grid our rhythm networks write on, on a
32nd (8 a beat), on a 64th (16 a beat), or finer. Per family, difficulty and stated tempo: share of steps off our grid,
and of charts with at least 2% of their steps on 32nds or finer.
  python research/scratch/fine_notes.py"""
import sys, pickle, collections, numpy as np
sys.path.insert(0, "src")

S = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] in ("train", "val")]
on = lambda b, k: np.abs(b * k - np.round(b * k)) < 1e-3
T = collections.defaultdict(lambda: np.zeros(7))                   # steps, on 12-grid, 32nd, 64th, finer, charts using 32nds+ (>= 2% of steps)
from place import STYLES  # noqa: E402  (family numbers)
for s in S:
    fam = s["style"]
    for c in s["charts"]:
        if c["slot"] > 4 or not c["is_step"].any():
            continue
        b = np.asarray(c["beat"], np.float64)[c["is_step"]]; g12 = on(b, 12); g8 = on(b, 8) & ~g12; g16 = on(b, 16) & ~g12 & ~g8; fine = ~(g12 | g8 | g16)
        bpm = c["bpm_max"]; band = "under 110" if bpm < 110 else "110-150" if bpm < 150 else "150 up"
        diff = ("Beginner-Easy", "Beginner-Easy", "Medium", "Hard", "Challenge")[c["slot"]]
        row = np.array([len(b), g12.sum(), g8.sum(), g16.sum(), fine.sum(), (1 - g12.mean()) >= 0.02, 1])
        for k in ((fam, diff, band), ("all", diff, band), ("all", "all", band), (fam, "all", "all")):
            T[k] += row
names = {v: k for k, v in STYLES.items()}
print("share of steps not on our 12-a-beat grid: on 32nds / on 64ths / finer | charts with 2%+ of steps off it (of charts)")
for k in sorted(T, key=lambda k: (str(k[0]), str(k[1]), str(k[2]))):
    t = T[k]; fam = k[0] if k[0] == "all" else names.get(k[0], k[0])
    print(f"  {fam:10s} {k[1]:14s} tempo {k[2]:9s} {int(t[0]):8d} steps: {100 * t[2] / t[0]:5.2f}% / {100 * t[3] / t[0]:5.2f}% / {100 * t[4] / t[0]:5.2f}% | {int(t[5])} of {int(t[6])} charts")
