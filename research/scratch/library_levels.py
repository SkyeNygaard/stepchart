"""How far each chart's number is from the difficulty its steps show, per number: human arcade test charts (2-minute cuts)
against our charts of Skye's full songs (songs/*/*.sm, or any folders given). Same estimator as level_spread.py (trees on steps
a second, most in 8 s, longest fast run, 16ths, jumps; trained on human arcade training charts). For Skye, 11-16: "a 13 varies
from impossible to not that hard".
  python research/scratch/level_spread_lib.py [folder ...]      (default: every song in songs/ but the "(step by step)" copies)"""
import sys, glob, numpy as np
sys.argv = sys.argv[:1] + ["__none__"] + sys.argv[1:]                    # level_spread reads its tags from argv; give it one with no files
exec(open("research/scratch/level_spread.py").read().split("names = [")[0])     # feats, human_rows, est (fitted), Xte/yte
from preview import chart_json
dirs = sys.argv[2:] or [d for d in glob.glob("songs/*/") if "step by step" not in d]
X, y = [], []
for d in dirs:
    for sm in glob.glob(f"{glob.escape(d)}*.sm"):
        for c in chart_json(sm)["charts"]:
            t = np.array([n[0] for n in c["notes"]]); rows, inv = np.unique(np.round(t, 3), return_inverse=True)
            q = np.array([n[2] for n in c["notes"]]); six = np.zeros(len(rows), bool); six[inv[q == 16]] = True
            f = feats(rows, np.bincount(inv), six)
            if f: X.append(f); y.append(c["meter"])
X, y = np.array(X), np.array(y)
print(f"{len(dirs)} songs, {len(y)} of our charts; {len(yte)} human arcade test charts")
print("number: estimated level typical (10-90%), share 2+ above its number / 2+ below  -  human test | ours")
for lo, hi in ((1, 5), (6, 8), (9, 10), (11, 12), (13, 14), (15, 16), (17, 19)):
    cell = []
    for XX, yy in ((Xte, yte), (X, y)):
        k = (yy >= lo) & (yy <= hi)
        if k.sum() < 3: cell.append(f"{'-':>32}"); continue
        d = est.predict(XX[k]) - yy[k]
        cell.append(f"{np.median(d):+5.1f} ({np.percentile(d, 10):+4.1f} to {np.percentile(d, 90):+4.1f}) {100 * np.mean(d >= 2):3.0f}% / {100 * np.mean(d <= -2):3.0f}%  n={k.sum()}")
    print(f"  {lo:2d}-{hi:2d}: " + "  |  ".join(cell))
