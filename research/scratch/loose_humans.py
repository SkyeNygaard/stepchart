"""What do HUMAN chart-makers do where the music leaves our tempo grid? (NOTEBOOK 11-17.) On songs the timing network
never trained on (its opinion for the busiest chart kept by follow_bench.py probs), every 5 s window is sorted by how
the moments the network is half sure of sit on OUR grid (slip_lib.windows2, the finer yardstick: pulse on our 16th or
triplet lines / pulse, shifted / no pulse). Per class:
human steps against the steps the network expects; human steps within 20 ms of such a moment; and the same moments
against the HUMAN chart's own lines there (a straight line through its rows from 1 s before to 1 s after the window;
skipped under 4 rows or when the rows do not lie on one line within 5 ms).
  python research/scratch/loose_humans.py [n songs]      (CPU)"""
import sys, pickle, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
import chart
from slip_lib import windows2, peaks, pulse
from kinds import NEW
OUT = pathlib.Path("runs/follow_probs")
busy = lambda s: max((c for c in s["charts"] if c["slot"] <= 4), key=lambda c: len(c["t"]), default=None)
S = [s for s in pickle.load(open("data/index.pkl", "rb")) if (s["split"] != "train" or s["pack"] in NEW) and abs(s["lag"]) <= 7 and s["lag_z"] >= 2.5
     and pathlib.Path(f"data/beats/{s['id']}.npz").exists() and (OUT / f"{s['id']}.npy").exists()]
if len(sys.argv) > 1: S = S[::max(1, len(S) // int(sys.argv[1]))][:int(sys.argv[1])]

def by_human(pk, tb, tt):
    """moments pk against the line through the human rows (beats tb, seconds tt): 0 on / 1 shifted / 2 loose, or -1"""
    if len(tt) < 4 or np.ptp(tb) < 2: return -1
    b, a = np.polyfit(tb, tt, 1)
    if b <= 0 or np.abs(a + b * tb - tt).max() > 0.005: return -1
    return pulse((pk - a) / b, b)[0]

KEEP = pathlib.Path("runs/follow_grids.pkl"); GRIDS = pickle.load(open(KEEP, "rb")) if KEEP.exists() else {}      # our grid per song, kept: laying it takes most of the time
R = []                                                              # (group, our class, expected, human steps, of them on a moment, on our 16th lines, class by the human's lines)
for n, s in enumerate(S):
    b = np.load(f"data/beats/{s['id']}.npz"); c = busy(s)
    if len(b["beats"]) < 16 or c is None: continue
    if s["id"] not in GRIDS: GRIDS[s["id"]] = chart.tempo_map(b["beats"], b["downbeats"], onset=chart.onset_strength(np.load(f"data/feat/{s['id']}.npy", mmap_mode="r")))[0]
    g = GRIDS[s["id"]]
    p = np.load(OUT / f"{s['id']}.npy").astype(np.float32); pk = peaks(p)
    rt, rb = c["t"].astype(float) + s["lag"] / 100, c["beat"].astype(float); ht = rt[c["is_step"]]
    grp = "official" if s.get("gold") else "new packs" if s["pack"] in NEW else "earlier fan-made"
    for w0, k, med, spread, m in windows2(g, p):
        h = ht[(ht >= w0) & (ht < w0 + 5)]; q = pk[(pk >= w0) & (pk < w0 + 5)]; near = (rt >= w0 - 1) & (rt < w0 + 6)
        on = int(np.minimum(np.abs(pk[np.clip(np.searchsorted(pk, h), 0, len(pk) - 1)] - h), np.abs(pk[np.clip(np.searchsorted(pk, h) - 1, 0, len(pk) - 1)] - h)).__lt__(0.02).sum()) if len(h) else 0
        ours = int((np.abs(np.asarray(g.time_at(np.round(np.asarray(g.beat_at(h), float) * 4) / 4), float) - h) < 0.02).sum()) if len(h) else 0
        R.append((grp, k, float(p[int(w0 * 100):int(w0 * 100) + 500].sum()), len(h), on, ours, by_human(q, rb[near], rt[near])))
    if n % 500 == 0: print(n, "of", len(S), flush=True)
pickle.dump(GRIDS, open(KEEP, "wb")); pickle.dump(R, open("runs/loose_humans.pkl", "wb"))
print("\nour grid says x the human's lines say: windows | human steps per step the network expects | human steps on a half-sure moment")
for k in (1, 2):
    for j, nm in ((0, "moments pulse on the human's lines"), (1, "shifted against the human's too"), (2, "no pulse against the human's either"), (-1, "the human chart has no steady line there")):
        a_ = np.array([x[2:] for x in R if x[1] == k and x[6] == j], float)
        if len(a_): print(f"  {('', 'pulse, shifted', 'no pulse')[k]:14s} x {nm:40s} {len(a_):5d} | {a_[:, 1].sum() / a_[:, 0].sum():.2f} | {100 * a_[:, 2].sum() / max(a_[:, 1].sum(), 1):3.0f}%")
names = ("pulse on ours", "pulse, shifted", "no pulse")
for grp, dense in [(a, b) for b in (None, False) for a in ("ALL", "official", "earlier fan-made", "new packs")]:
    r = [x for x in R if grp in ("ALL", x[0]) and (dense is None or x[2] <= 20)]
    print(f"\n{grp}{'' if dense is None else ', only windows where the network expects 20 steps or fewer (as at level 12 on a full song)'}: {len(r)} windows")
    print("  our grid says   windows | steps the network expects / human steps, per window | human per expected | human steps on a half-sure moment | on our 16th lines | against the HUMAN's lines: pulse on them / shifted / no pulse (of windows where the chart has a steady line) | no steady line or under 4 rows")
    for k in range(3):
        a = np.array([x[2:] for x in r if x[1] == k], float)
        if not len(a): continue
        fit = a[a[:, 4] >= 0, 4]; sh = [100 * np.mean(fit == j) for j in range(3)] if len(fit) else [np.nan] * 3
        print(f"  {names[k]:14s} {len(a):7d} | {a[:, 0].mean():5.1f} / {a[:, 1].mean():5.1f} | {a[:, 1].sum() / a[:, 0].sum():.2f} | {100 * a[:, 2].sum() / max(a[:, 1].sum(), 1):3.0f}% | {100 * a[:, 3].sum() / max(a[:, 1].sum(), 1):3.0f}% | "
              f"{sh[0]:3.0f}% / {sh[1]:3.0f}% / {sh[2]:3.0f}% (of {len(fit)}) | {100 * np.mean(a[:, 4] < 0):3.0f}%")
