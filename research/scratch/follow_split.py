"""A look INSIDE the grid-following benchmark (follow_bench.py bench failed its rule: 51 songs better, 51 worse). Per
moved stretch, at the loosest guard: how far it was moved, and the human's steps within 20 ms of our 16th lines there
before -> after. Sorted by the size of the move, and by where the human's steps sat BEFORE the move (on our lines
already = the timing network's moments are off, not the grid; off our lines = the grid was off). Songs are split in two
halves by a hash of their id: a pattern counts only if both halves show it. CPU only.
  python research/scratch/follow_split.py [guard, default 1.0]"""
import sys, pickle, pathlib, zlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
import chart
from kinds import NEW
from follow import follow
OUT = pathlib.Path("runs/follow_probs"); KEEP = pathlib.Path("runs/follow_grids.pkl"); GRIDS = pickle.load(open(KEEP, "rb")) if KEEP.exists() else {}
edge = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
busy = lambda s: max((c for c in s["charts"] if c["slot"] <= 4), key=lambda c: len(c["t"]), default=None)
S = [s for s in pickle.load(open("data/index.pkl", "rb")) if (s["split"] != "train" or s["pack"] in NEW) and abs(s["lag"]) <= 7 and s["lag_z"] >= 2.5
     and pathlib.Path(f"data/beats/{s['id']}.npz").exists() and (OUT / f"{s['id']}.npy").exists()]
fit = lambda g, t: float(np.mean(np.abs(np.asarray(g.time_at(np.round(np.asarray(g.beat_at(t), float) * 4) / 4), float) - t) < 0.02))
R = []                                                              # (half, |ms|, before, after, seconds, official, tracker's beats there: ms off the grid's 8th lines, their spread, ms of the move with its sign)
for s in S:
    b = np.load(f"data/beats/{s['id']}.npz"); c = busy(s)
    if len(b["beats"]) < 16 or c is None: continue
    if s["id"] not in GRIDS: GRIDS[s["id"]] = chart.tempo_map(b["beats"], b["downbeats"], onset=chart.onset_strength(np.load(f"data/feat/{s['id']}.npy", mmap_mode="r")))[0]
    g0 = GRIDS[s["id"]]; g1, sec = follow(g0, np.load(OUT / f"{s['id']}.npy").astype(np.float32), edge=edge); t = c["t"][c["is_step"]].astype(float) + s["lag"] / 100
    for x in sec:
        h = t[(t >= x["from_s"]) & (t < x["to_s"])]
        tb = b["beats"][(b["beats"] >= x["from_s"]) & (b["beats"] < x["to_s"])].astype(float); off = tb - np.asarray(g0.time_at(np.round(np.asarray(g0.beat_at(tb), float) * 2) / 2), float) if len(tb) >= 4 else np.array([np.nan])
        if len(h) >= 8: R.append((zlib.crc32(s["id"].encode()) % 2, abs(x["ms"]), fit(g0, h), fit(g1, h), x["to_s"] - x["from_s"], 2 if s.get("gold") else 0 if s["pack"] in NEW else 1, 1000 * np.median(off), 1000 * (np.percentile(off, 75) - np.percentile(off, 25)), x["ms"]))
pickle.dump(GRIDS, open(KEEP, "wb")); A = np.array(R, float)
print(f"guard {edge}: {len(A)} moved stretches with 8+ human steps, {A[:, 4].sum() / 60:.0f} minutes")
def line(name, m):
    a = A[m]
    if not len(a): return
    d = a[:, 3] - a[:, 2]; print(f"  {name:34s} {len(a):4d} stretches | human steps on our lines {a[:, 2].mean():.2f} -> {a[:, 3].mean():.2f} | better by 0.05+: {int((d > 0.05).sum()):3d}, worse: {int((d < -0.05).sum()):3d}")
for half in (0, 1, None):
    print("half", half if half is not None else "both"); h = (A[:, 0] == half) if half is not None else np.ones(len(A), bool)
    for lo, hi in ((25, 35), (35, 45), (45, 60), (60, 999)): line(f"moved by {lo}-{hi if hi < 999 else ''} ms", h & (A[:, 1] >= lo) & (A[:, 1] < hi))
    with_move, on_grid = np.abs(A[:, 6] - A[:, 8]) <= 15, np.abs(A[:, 6]) <= 15
    line("TRACKER's beats moved the same way", h & with_move & ~on_grid); line("TRACKER's beats stayed on the grid", h & on_grid & ~with_move); line("tracker: both / neither / too few", h & ~(with_move ^ on_grid))
    for lo, hi, nm in ((0.7, 1.01, "human was ON our lines (0.7+)"), (0.3, 0.7, "human half on our lines"), (0, 0.3, "human was OFF our lines (under 0.3)")): line(nm, h & (A[:, 2] >= lo) & (A[:, 2] < hi))
print("by whose charts (both halves)")
for k, nm in ((2, "official charts"), (1, "earlier fan-made"), (0, "packs added 11-16 (fan-made)")):
    line(nm, A[:, 5] == k)
    for lo, hi in ((25, 45), (45, 999)): line(f"   moved by {lo}-{hi if hi < 999 else ''} ms", (A[:, 5] == k) & (A[:, 1] >= lo) & (A[:, 1] < hi))
