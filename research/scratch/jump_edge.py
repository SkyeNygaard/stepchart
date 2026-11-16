"""How near the 16th may a beat jump's two sides sit (chart.jump's `edge`)? For each setting: songs where it fires, and
the HUMAN chart's steps within 20 ms of our lines without -> with the correction: the busiest chart on 16th lines, and
the easiest chart on 8th lines (that one sees a grid moved by a 16th, which the first cannot)."""
import sys, pickle, pathlib, functools, numpy as np
sys.path.insert(0, "src")
import chart
songs = [s for s in pickle.load(open("data/index.pkl", "rb")) if abs(s["lag"]) <= 7 and s["lag_z"] >= 2.5 and pathlib.Path(f"data/beats/{s['id']}.npz").exists() and pathlib.Path(f"data/feat/{s['id']}.npy").exists()]
def fit(grid, s, c, per):
    t = c["t"].astype(float) + s["lag"] / 100
    return float(np.mean(np.abs(grid.time_at(np.round(grid.beat_at(t) * per) / per) - t) < 0.02))
base, cand = chart.jump, {}
for s in songs:                                             # first pass with the loosest setting: only those songs can fire at all
    b = np.load(f"data/beats/{s['id']}.npz")
    if len(b["beats"]) < 16: continue
    on = chart.onset_strength(np.load(f"data/feat/{s['id']}.npy", mmap_mode="r"))
    chart.jump = functools.partial(base, edge=1.0); g1, i1 = chart.tempo_map(b["beats"], b["downbeats"], onset=on)
    if i1.get("jump"): cand[s["id"]] = (s, b, on)
print(len(songs), "songs;", len(cand), "fire with no guard at all")
for e in (0.5, 0.6, 0.65, 0.7, 0.75, 0.8, 1.0):
    R = []
    for sid, (s, b, on) in cand.items():
        chart.jump = functools.partial(base, edge=e); g1, i1 = chart.tempo_map(b["beats"], b["downbeats"], onset=on)
        if not i1.get("jump"): continue
        keep = chart.jumped; chart.jumped = lambda g, z, t0, p, info: (g, info); g0, i0 = chart.tempo_map(b["beats"], b["downbeats"], onset=on); chart.jumped = keep
        busy, easy = max(s["charts"], key=lambda c: len(c["t"])), min(s["charts"], key=lambda c: len(c["t"]))
        R.append((sid, s["split"], round(float(i1["bpm"]), 1), i1["jump"]["ms"], i1["jump"]["before_ms"], fit(g0, s, busy, 4), fit(g1, s, busy, 4), fit(g0, s, easy, 2), fit(g1, s, easy, 2)))
    A = np.array([r[5:] for r in R])
    print(f"edge {e}: fires on {len(R)} | busiest chart on 16th lines {A[:, 0].mean():.3f} -> {A[:, 1].mean():.3f} (better {int((A[:, 1] > A[:, 0] + 0.01).sum())}, worse {int((A[:, 1] < A[:, 0] - 0.01).sum())}) | easiest chart on 8th lines {A[:, 2].mean():.3f} -> {A[:, 3].mean():.3f} (better {int((A[:, 3] > A[:, 2] + 0.01).sum())}, worse {int((A[:, 3] < A[:, 2] - 0.01).sum())}, worse by 0.2+ {int((A[:, 3] < A[:, 2] - 0.2).sum())})")
    for r in R:
        if r[8] < r[7] - 0.03 or r[6] < r[5] - 0.03: print(f"       worse: {r[0]} {r[1]} {r[2]} BPM jump {r[3]:+d} before {r[4]:+d} | 16th lines {r[5]:.2f}->{r[6]:.2f} | easy on 8th lines {r[7]:.2f}->{r[8]:.2f}")
    if False:
        for r in sorted(R, key=lambda r: max(abs(r[4]), abs(r[4] + r[3])) / (60 / r[2] / 4)): print("    ", r[0], r[1], r[2], f"jump {r[3]:+d} ms, before {r[4]:+d} | nearest-to-16th side at {max(abs(r[4]), abs(r[4] + r[3])) / (1000 * 60 / r[2] / 4):.2f} of the way | 16th lines {r[5]:.2f}->{r[6]:.2f} | easy on 8th lines {r[7]:.2f}->{r[8]:.2f}")
