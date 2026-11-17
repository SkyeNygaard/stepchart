"""The rhythm network's training inputs with PLANTED off-grid stretches (NOTEBOOK 11-17). In a share of the training
songs, for one or two stretches of 8-30 s, everything the network is shown about the sound (the timing network's
opinion, the loudness rise) is slid against the note lines - by one steady offset of 30-70 ms, or by an offset that
wanders within about 70 ms - while the human chart, the answer, stays as it is. So it meets what an interlude off the
song's tempo grid looks like, with a human's steps on the lines through it. Validation songs are left clean. Same
songs as the folder named as <like> (so that only the planting differs from the network trained on that folder).
  python research/scratch/prep_shift.py <timing model> <like: 48-grid folder> <out 48-grid folder> <out half-bar folder> [share of songs, default 0.3]
  python research/scratch/prep_shift.py check"""
import sys, zlib, pickle, subprocess, numpy as np
sys.path[:0] = ["src", "research/scratch"]

def plan(z, share):
    """-> None (song left alone) or, per 10 ms frame, the frame whose sound is shown there"""
    T = len(z); rng = np.random.default_rng(zlib.crc32(np.asarray(z[:2000], np.float32).tobytes()))
    if rng.random() >= share: return None
    idx = np.arange(T, dtype=np.float64)
    for _ in range(int(rng.integers(1, 3))):
        n = int(rng.integers(800, 3000)); a = int(rng.integers(0, max(T - n, 1))); b = min(a + n, T); k = np.arange(b - a) / 100.0
        if rng.random() < 0.5: d = np.full(b - a, float(rng.choice([-1, 1]) * rng.integers(3, 8)))      # one steady offset, 30-70 ms
        else: d = sum(rng.uniform(2, 4) * np.sin(2 * np.pi * k / rng.uniform(1.5, 6.0) + rng.uniform(0, 6.28)) for _ in range(2))   # wanders
        idx[a:b] += d
    return np.clip(np.round(idx).astype(int), 0, T - 1)

if sys.argv[1] == "check":
    rng = np.random.default_rng(0); P = [plan(rng.normal(size=12000).astype(np.float32), 0.3) for _ in range(400)]; hit = [p for p in P if p is not None]
    off = np.concatenate([p - np.arange(len(p)) for p in hit]); moved = np.mean([np.mean(p != np.arange(len(p))) for p in hit])
    assert 0.22 < len(hit) / 400 < 0.38 and np.abs(off).max() <= 15 and 0.08 < moved < 0.45, (len(hit), np.abs(off).max(), moved)
    z = rng.normal(size=12000).astype(np.float32); assert all(np.array_equal(plan(z, 1.0), plan(z, 1.0)) for _ in range(3))      # the same song, the same stretches: every chart and both views of it
    print(f"ok: {len(hit)} of 400 songs planted; in them {moved:.0%} of frames moved, typically by {10 * np.median(np.abs(off[off != 0])):.0f} ms, at most {10 * np.abs(off).max()} ms; so {len(hit) / 400 * moved:.0%} of all training music"); sys.exit()

import place, place3, bars
name, like, out48, out24 = sys.argv[1:5]; share = float(sys.argv[5]) if len(sys.argv) > 5 else 0.3; PLANT = [False]; N = [0, 0]
keep = {r["song"] for sp in ("val", "train") for r in pickle.load(open(f"{like}/{sp}.pkl", "rb"))}
load, index, view = place3.load_model, place.index, bars.bar_view
place3.load_model = lambda _n, dev, *a: load(name, dev, *a)
place.index = lambda: [s for s in index() if s["id"] in keep]
def bar_view(c, lag, prob, z, P=48, low=None):
    idx = plan(z, share) if PLANT[0] else None; N[idx is not None] += 1
    return view(c, lag, prob, z, P, low) if idx is None else view(c, lag, prob[idx], z[idx], P, None if low is None else low[idx])
bars.bar_view = bar_view; bars.DATA = out48
bars.prep("mps", splits=("val",)); PLANT[0] = True; N[:] = [0, 0]; bars.prep("mps", splits=("train",))
print(f"training charts left alone {N[0] // 2}, with a planted stretch {N[1] // 2}")
sys.exit(subprocess.run([sys.executable, "-W", "ignore", "src/halfbar.py", "prep", out48, out24]).returncode)
