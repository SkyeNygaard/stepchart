"""12-04 (NOTEBOOK "f15 results"): where on Skye's videos did f15 add steps against Flow (f14), at level 13? Per 10 s
window: the window's kind (N no beat, q quiet with a beat, . music; video_marks.kinds), its loudness (standard deviations
from the video's own average, -2..2), and each writer's steps. Reads stored charts only (runs/vid1203/f14, runs/videos_f15).
  python research/scratch/f15_breaks.py"""
import sys, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
import video_marks as vm
from spam_table import gen

A, B, LV = pathlib.Path("runs/vid1203/f14"), pathlib.Path("runs/videos_f15"), 13
rows = []                                                          # (video, start, kind, loudness, beat sureness, f14 steps, f15 steps)
for v in sorted(p.name for p in B.iterdir() if p.is_dir() and any(p.glob("*.sm"))):
    z = np.load(vm.FEAT / f"{v}.npz"); R, _ = vm.windows(z); k = vm.kinds(R)
    ta, tb = (gen(next((d / v).glob("*.sm")), LV)[0] for d in (A, B))
    for (a, _, sure, loud, _), kk in zip(R, k):
        rows.append((v, int(a), kk, loud, sure, int(((ta >= a) & (ta < a + vm.W)).sum()), int(((tb >= a) & (tb < a + vm.W)).sum())))
print(f"{len(rows)} windows of 10 s, level {LV}: steps a second, f14 -> f15, by kind and loudness")
for kk, name in (("N", "no beat"), ("q", "quiet, beat"), (".", "music")):
    for lo, hi in ((-9, -1), (-1, -0.3), (-0.3, 0.3), (0.3, 9)):
        s = [r for r in rows if r[2] == kk and lo <= r[3] < hi]
        if s: print(f"  {name:12s} loudness {lo:4.1f} to {hi:4.1f}: {len(s):4d} windows | {np.mean([r[5] for r in s]) / vm.W:4.2f} -> {np.mean([r[6] for r in s]) / vm.W:4.2f}")
print("no-beat windows where f15 wrote the most steps more than f14:")
for r in sorted([r for r in rows if r[2] == "N"], key=lambda r: r[5] - r[6])[:12]:
    print(f"  {r[0][:32]:32s} {vm.mmss(r[1]):>6s} loudness {r[3]:5.2f} beat sureness {r[4]:.2f} | f14 {r[5]:3d} f15 {r[6]:3d}")

# near the end (12-04, second look): steps a second in the last 16 s before the audio ends, against the rest of the video
print("videos, level 13: steps a second in the last 16 s before the last music / the rest (end of audio from the loudness curve)")
for d in (A, B):
    x = []
    for v in sorted(p.name for p in B.iterdir() if p.is_dir() and any(p.glob("*.sm"))):
        T = len(np.load(vm.FEAT / f"{v}.npz")["arc"]) / 100.0; t = gen(next((d / v).glob("*.sm")), LV)[0]
        x.append((((t >= T - 16)).sum() / 16, (t < T - 16).sum() / (T - 16)))
    x = np.array(x); print(f"  {d.name:12s} last 16 s {x[:, 0].mean():4.2f} | rest {x[:, 1].mean():4.2f}")
