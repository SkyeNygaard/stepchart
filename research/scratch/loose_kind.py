"""Are the "loose" windows of the 17 kept songs really without a pulse, or do their moments sit on finer note lines
(16ths, triplets) that the eighth-note yardstick of slip_lib.windows cannot see? Per window called loose or shifted:
share of the half-sure moments (0.25+, level 12) within 20 ms of our 8th / 16th / triplet (12th and 24th) lines, and how
sharply they bunch around the 16th lines and around the 24th lines (0 = spread evenly, 1 = all at one offset; evenly
spread moments give about 1 / sqrt(count)). CPU only.
  python research/scratch/loose_kind.py"""
import sys, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
from slip_lib import load, peaks, windows, grid_of

def lines(g, t):
    b = np.asarray(g.beat_at(t), float); off = lambda n: np.abs(np.asarray(g.time_at(np.round(b * n) / n), float) - t) < 0.02
    e, s, tr = off(2), off(4), off(6)                                 # 8th lines; 16th lines; 24th lines (which hold the 12ths)
    bunch = lambda n: (lambda z: (abs(z), np.angle(z) / (2 * np.pi * n)))(np.exp(2j * np.pi * n * b).mean())
    return e.mean(), (s & ~e).mean(), (tr & ~e & ~s).mean(), (~(e | s | tr)).mean(), bunch(4), bunch(6), float(np.median(np.diff(np.asarray(g.time_at([b.mean(), b.mean() + 1]), float))))

tot = {}; rows = []
for f in sorted(pathlib.Path("runs/slip_cache").glob("*.npz")):
    s = load(f); g, _ = grid_of(s); pk = peaks(s["raw"])
    for w0, k, med, spread, m in windows(g, s["raw"]):
        t = pk[(pk >= w0) & (pk < w0 + 5)]; e, s16, tr, none, (r4, o4), (r6, o6), beat = lines(g, t)
        best = max(r4, r6); kind = "pulse on our lines" if best >= 0.5 and abs((o4 if r4 >= r6 else o6) * beat) <= 0.02 else "pulse, shifted" if best >= 0.5 else "no pulse"
        tot.setdefault(("on the grid", "shifted", "loose")[k], []).append((kind, e, s16, tr, none, len(t)))
        if k: rows.append(f"  {s['name'][:22]:22s} {w0:4d} s {('', 'shifted', 'loose')[k]:8s} {len(t):3d} moments | on 8th {e:4.0%} 16th {s16:4.0%} triplet {tr:4.0%} none {none:4.0%} | bunching 16th {r4:.2f} ({1000 * o4 * beat:+4.0f} ms) triplet {r6:.2f} ({1000 * o6 * beat:+4.0f} ms) -> {kind}")
print("\n".join(rows))
print("\nby the eighth-note yardstick -> by the finer one (windows) ; moments on 8th / 16th-only / triplet-only / no line")
for k, v in tot.items():
    c = {x: sum(r[0] == x for r in v) for x in ("pulse on our lines", "pulse, shifted", "no pulse")}; a = np.array([r[1:5] for r in v])
    print(f"  {k:12s} {len(v):4d}: {c} ; {a[:, 0].mean():.0%} / {a[:, 1].mean():.0%} / {a[:, 2].mean():.0%} / {a[:, 3].mean():.0%}")
