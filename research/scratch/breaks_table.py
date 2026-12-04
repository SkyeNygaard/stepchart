"""12-04 (NOTEBOOK "f15 results", "Which f15 change"): where on Skye's videos does each writer put its steps, at level 13?
Per 10 s window: its kind (N no beat, q quiet with a beat, . music; video_marks.kinds) and its loudness (standard
deviations from the video's own average); steps a second per writer. Also the last 16 s before each video's audio ends,
and the Tiny Desk talking break. Reads stored charts only (runs/videos_<writer>/).
  python research/scratch/breaks_table.py f14 f15 f16 ...      (the first is the one the others are set against)"""
import sys, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
import video_marks as vm
from spam_table import gen

W, LV = sys.argv[1:], 13
D = {w: pathlib.Path(f"runs/videos_{w}") for w in W}
vids = sorted(set.intersection(*[{p.name for p in d.iterdir() if p.is_dir() and any(p.glob("*.sm"))} for d in D.values()]))
rows, ends = [], {w: [] for w in W}                                # rows: (video, start, kind, loudness, steps per writer)
for v in vids:
    z = np.load(vm.FEAT / f"{v}.npz"); R, _ = vm.windows(z); k = vm.kinds(R); T = len(z["arc"]) / 100.0
    t = {w: gen(next((D[w] / v).glob("*.sm")), LV)[0] for w in W}
    for w in W: ends[w].append(((t[w] >= T - 16).sum() / 16, (t[w] < T - 16).sum() / (T - 16)))
    for (a, _, _, loud, _), kk in zip(R, k): rows.append((v, int(a), kk, loud, [int(((t[w] >= a) & (t[w] < a + vm.W)).sum()) for w in W]))
print(f"{len(vids)} videos, {len(rows)} windows of 10 s, level {LV}: steps a second | " + " | ".join(W))
for kk, name in (("N", "no beat"), ("q", "quiet, beat"), (".", "music")):
    for lo, hi in ((-9, -1), (-1, -0.3), (-0.3, 0.3), (0.3, 9)):
        s = [r for r in rows if r[2] == kk and lo <= r[3] < hi]
        if s: print(f"  {name:12s} loudness {lo:4.1f} to {hi:4.1f}: {len(s):4d} windows in {len({r[0] for r in s}):2d} videos | " + " | ".join(f"{np.mean([r[4][i] for r in s]) / vm.W:4.2f}" for i in range(len(W))))
    s = [r for r in rows if r[2] == kk and not any(r[0].startswith("Mike D") for _ in [0])]
    if kk == "N" and s: print(f"  no beat, Tiny Desk left out: {len(s):4d} windows in {len({r[0] for r in s}):2d} videos | " + " | ".join(f"{np.mean([r[4][i] for r in s]) / vm.W:4.2f}" for i in range(len(W))))
print("  last 16 s before the audio ends / the rest: " + " | ".join(f"{w} {np.mean([e[0] for e in ends[w]]):4.2f} / {np.mean([e[1] for e in ends[w]]):4.2f}" for w in W))
tiny = [r for r in rows if r[0].startswith("Mike D")]
if tiny: print("  Tiny Desk talking break 4:30-5:10: " + " | ".join(f"{w} {sum(r[4][i] for r in tiny if 270 <= r[1] < 310)}" for i, w in enumerate(W)))
print(f"  no-beat windows where {W[-1]} wrote the most steps more than {W[0]}:")
for r in sorted([r for r in rows if r[2] == "N"], key=lambda r: r[4][0] - r[4][-1])[:6]:
    print(f"    {r[0][:30]:30s} {vm.mmss(r[1]):>6s} loudness {r[3]:5.2f} | " + " ".join(f"{x:3d}" for x in r[4]))
