"""A tempo grid that follows a stretch of the song whose beat sits steadily off it (NOTEBOOK 11-17: an interlude on its
own clock; nothing in it lands on a note line and the chart goes empty there). The ruler is the timing network's own
opinion at the hardest level: the moments it is at least half sure of.
  follow(grid, prob) -> (grid, [sections moved])
Per 16 beats: how late those moments sit after the grid's 8th-note lines and how sharply they agree. A run of 2+ such
stretches that agree (sharpness 0.5+, within 20 ms of the run's middle), 25 ms or more off the lines and not near a 16th
(a rhythm on the 16ths is not a late clock: chart.jump's `edge`), gets the grid moved onto it - one stretched beat going
in and one squeezed coming out, each put where the moments stop fitting the old place and start fitting the new.
  python research/scratch/follow.py        the 17 kept songs (slip_cache.py): 5 s windows on / shifted / loose, before -> after"""
import sys, numpy as np
sys.path[:0] = ["src", "research/scratch"]
from chart import Grid

def moments(prob, th=0.25):
    pk = np.flatnonzero((prob[1:-1] >= th) & (prob[1:-1] >= prob[:-2]) & (prob[1:-1] > prob[2:])) + 1
    return pk / 100.0, np.asarray(prob, float)[pk]

def placed(grid, t):
    """each moment's beat, its angle on the 8th-note circle (0 = on a line, + = late) and the 8th note's length there"""
    b = np.asarray(grid.beat_at(t), float); near = np.round(b * 2) / 2
    e = np.asarray(grid.time_at(near + 0.5), float) - np.asarray(grid.time_at(near), float)
    return b, 2 * np.pi * (t - np.asarray(grid.time_at(near), float)) / e, e

def follow(grid, prob, span=16, least=0.025, clear=0.5, rows_min=2, edge=0.6, together=0.02, few=6):
    t, w = moments(prob)
    if len(t) < 4 * few: return grid, []
    b, ang, e = placed(grid, t); k0 = span * np.floor(b.min() / span); R = []
    for k in np.arange(k0, b.max() + 1, span):                   # per `span` beats: first beat, seconds late, sharpness, moments, 8th length
        m = (b >= k) & (b < k + span); c = (w[m] * np.exp(1j * ang[m])).sum() / max(w[m].sum(), 1e-9); el = float(np.median(e[m])) if m.any() else 0.0
        R.append((k, np.angle(c) / (2 * np.pi) * el, abs(c), int(m.sum()), el))
    R = np.array(R); ok = (R[:, 2] >= clear) & (R[:, 3] >= few) & (np.abs(R[:, 1]) >= least)
    sections, i = [], 0
    while i < len(R):
        j = i
        while ok[i] and j + 1 < len(R) and ok[j + 1] and abs(R[j + 1, 1] - np.median(R[i:j + 1, 1])) <= together: j += 1
        if ok[i] and j + 1 - i >= rows_min and abs(np.median(R[i:j + 1, 1])) <= edge * np.median(R[i:j + 1, 4]) / 2:      # (the guard on the run's middle, as chart.jump has it on each side's)
            d = float(np.median(R[i:j + 1, 1])); ka, kb = R[i, 0], R[j, 0] + span
            def turn(lo, hi, into):                               # the beat at which the moments between beats lo and hi stop fitting one place and fit the other
                m = np.flatnonzero((b >= lo) & (b < hi))
                if len(m) < 2: return (lo + hi) / 2
                old, new = w[m] * np.cos(ang[m]), w[m] * np.cos(ang[m] - 2 * np.pi * d / e[m]); first, then = (old, new) if into else (new, old)
                q = int(np.argmax(np.concatenate([[0], np.cumsum(first)]) + np.concatenate([np.cumsum(then[::-1])[::-1], [0]])))
                return float(np.floor(b[m[min(q, len(m) - 1)]])) - 1 if q < len(m) else float(np.floor(b[m[-1]]))
            ki = turn(ka - span, ka + span, True) if i > 0 else grid.b[0] - 2      # (a run from the very start: the song begins in the moved place)
            ko = turn(kb - span, kb + span, False) if j + 1 < len(R) else grid.b[-1] + 2
            if ko > ki + span: sections.append((ki, ko, d))
        i = j + 1
    if not sections: return grid, []
    shift = lambda x: sum(d * (np.clip(x - ki, 0, 1) - np.clip(x - ko, 0, 1)) for ki, ko, d in sections)
    nb = np.array(sorted({float(x) for x in grid.b} | {x for ki, ko, _ in sections for x in (ki, ki + 1, ko, ko + 1) if grid.b[0] < x < grid.b[-1]}))
    g = Grid(nb, np.asarray(grid.time_at(nb), float) + shift(nb))
    return g, [{"from_s": round(float(g.time_at(max(ki + 1, grid.b[0]))), 1), "to_s": round(float(g.time_at(min(ko, grid.b[-1]))), 1), "ms": round(1000 * d)} for ki, ko, d in sections]

if __name__ == "__main__":
    g0 = Grid([0.0, 400.0], [1.0, 201.0]); rng = np.random.default_rng(0); p = np.zeros(21000, np.float32)       # 120 BPM; beats 96-160 (49-81 s) sit 70 ms late
    for k in np.arange(0, 400, 0.5): p[int(round(100 * (1.0 + 0.5 * k + (0.07 if 96 <= k < 160 else 0.0)))) + int(rng.integers(-1, 2))] = 0.6
    g1, sec = follow(g0, p); assert len(sec) == 1 and sec[0]["ms"] in range(60, 80) and abs(sec[0]["from_s"] - 49) < 2 and abs(sec[0]["to_s"] - 81) < 2, sec
    assert abs(float(g1.time_at(120.0)) - 61.07) < 0.012 and abs(float(g1.time_at(40.0)) - 21.0) < 1e-6 and abs(float(g1.time_at(300.0)) - 151.0) < 1e-6
    assert follow(g0, np.where(np.arange(21000) % 25 == 0, 0.6, 0.0).astype(np.float32))[1] == []                 # everything on the lines: nothing moves
    import pathlib
    from slip_lib import load, grid_of, windows
    tot = np.zeros((2, 3), int); moved_from = np.zeros((3, 3), int)
    for f in sorted(pathlib.Path("runs/slip_cache").glob("*.npz")):
        s = load(f); g, info = grid_of(s); g2, sec = follow(g, s["raw"]); A, B = windows(g, s["raw"]), windows(g2, s["raw"]); kb = {x[0]: x[1] for x in B}
        for x in A:
            if x[0] in kb: moved_from[x[1], kb[x[0]]] += 1
        tot[0] += np.bincount([x[1] for x in A], minlength=3); tot[1] += np.bincount([x[1] for x in B], minlength=3)
        left = [x for x in B if x[1] == 1]; lost = [x[0] for x in A if x[1] == 0 and kb.get(x[0], 0) != 0]
        if left or lost: print(f"{s['name'][:26]:26s} still shifted: " + " ".join(f"{x[0]}({1000 * x[2]:+.0f} ms, spread {1000 * x[3]:.0f})" for x in left) + (f" | was on the grid, no longer: {lost}" if lost else ""))
        if sec: print(f"{s['name'][:26]:26s} moved: " + "; ".join(f"{x['from_s']}-{x['to_s']} s by {x['ms']:+d} ms" for x in sec))
    print(f"17 songs, 5 s windows on / shifted / loose: before {tot[0].tolist()} -> after {tot[1].tolist()}")
    print("  what became of them (rows: before on / shifted / loose; columns: after on / shifted / loose): " + " | ".join(str(r.tolist()) for r in moved_from))
