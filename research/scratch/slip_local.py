"""Can a tempo of its own explain the stretches that sit loose on the song's grid? Per 10 s window (stepped 5 s) with 8+
moments the timing network is half sure of: how well those moments agree with the 8th-note lines (0..1; the size of
their mean on the 8th-note circle, weighted by how sure) - on the song's own tempo with the best local shift, and on
the best tempo within 8% of it. On-grid windows give the same search its control: how much a free tempo "improves"
a window that needed nothing.
  python research/scratch/slip_local.py"""
import sys, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
from slip_lib import load, peaks, windows, grid_of

def agree(t, w, period):                                         # 8th-note lines every period / 2
    return abs((w * np.exp(2j * np.pi * t / (period / 2))).sum() / w.sum())

rows = []
for f in sorted(pathlib.Path("runs/slip_cache").glob("*.npz")):
    s = load(f); g, info = grid_of(s); kind = {w[0]: w[1] for w in windows(g, s["raw"])}; pk = peaks(s["raw"]); wt = s["raw"][np.round(pk * 100).astype(int)]
    period = 60.0 / info["bpm"]; C = period * np.linspace(0.92, 1.08, 321)
    for a in sorted(kind):
        if a + 5 not in kind: continue
        m = (pk >= a) & (pk < a + 10)
        if m.sum() < 8: continue
        own = agree(pk[m], wt[m], period); sc = np.array([agree(pk[m], wt[m], c) for c in C]); k = int(sc.argmax())
        rows.append((s["name"], a, max(kind[a], kind[a + 5]), own, sc[k], 60 / C[k], info["bpm"]))
R = np.array([(r[2], r[3], r[4], r[5] / r[6]) for r in rows])
for kd, nm in ((0, "on the grid"), (1, "shifted"), (2, "loose")):
    A = R[R[:, 0] == kd]
    if len(A): print(f"{nm:12s} {len(A):4d} windows | agreement on the song's tempo, typical {np.median(A[:, 1]):.2f} | on the best tempo within 8% {np.median(A[:, 2]):.2f} | windows where the best tempo reaches 0.8+: {100 * (A[:, 2] >= 0.8).mean():.0f}% (on the song's own tempo: {100 * (A[:, 1] >= 0.8).mean():.0f}%) | best tempo differs from the song's by 1%+: {100 * (np.abs(A[:, 3] - 1) >= 0.01).mean():.0f}%")
print("loose and shifted windows, one by one (song, second, agreement on the song's tempo -> on the best, best tempo as a share of the song's):")
for r in rows:
    if r[2]: print(f"  {r[0][:22]:22s} {r[1]:3d} {'shifted' if r[2] == 1 else 'loose':7s} {r[3]:.2f} -> {r[4]:.2f} at {r[5] / r[6]:.3f}")
