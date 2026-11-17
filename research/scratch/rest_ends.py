"""Where does a chart come back in after a rest? (Skye, 11-16: "the rests are not consistently ending on solid notes that make
sense".) For every rest of at least 2 beats (and of at least a bar) on the 54 test songs: is the step that ends it on the
first beat of a bar, on another beat, on an off-beat eighth, or finer; and is there a strong sound there (loudness rise
above 2 standard deviations within 20 ms, bars.onset_z). Human charts vs our kept pipeline runs.
  python research/scratch/rest_ends.py tag [tag ...]      (runs/eval_<tag>_test)"""
import sys, pickle, pathlib, numpy as np
sys.path.insert(0, "src")
from place import usable, FPS
from preview import chart_json
import bars

songs = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == "test" and usable(s) and s["style"] == "ddr_ac"}
Z = {}; TOL = 0.08          # beats: about 40 ms at 120 BPM - ours sit 10-20 ms off the human timing even when right
def z_of(sid):
    if sid not in Z:
        mel = np.asarray(np.load(f"data/feat/{sid}.npy", mmap_mode="r"), np.float32); Z[sid] = bars.onset_z(mel, len(mel))
    return Z[sid]

def ends(beat, t, z, min_gap):
    """beat, t: one entry per step row; -> [(kind, strong)] for rests of min_gap beats or more."""
    out = []
    for i in np.flatnonzero(np.diff(beat) >= min_gap - 1e-3) + 1:
        ph = beat[i] % 4; f = int(round(t[i] * FPS)); strong = z[max(f - 2, 0):f + 3].max() > 2 if f < len(z) else False
        kind = 0 if min(ph, 4 - ph) < TOL else 1 if abs(ph - round(ph)) < TOL else 2 if abs(ph * 2 - round(ph * 2)) < 2 * TOL else 3
        out.append((kind, strong))
    return out

def table(rows, label):
    a = np.array(rows, float)
    if not len(a): return f"  {label:22s} none"
    k = a[:, 0]
    return (f"  {label:22s} {len(a):5d} rests | ends on beat 1 of a bar {100 * (k == 0).mean():4.0f}%, another beat {100 * (k == 1).mean():4.0f}%, "
            f"off-beat 8th {100 * (k == 2).mean():4.0f}%, finer {100 * (k == 3).mean():4.0f}% | on a strong sound {100 * a[:, 1].mean():4.0f}%")

for gap in (2, 4):
    print(f"rests of {gap}+ beats")
    hum = []
    for s in songs.values():
        z = z_of(s["id"])
        for c in s["charts"]:
            if c["slot"] > 4: continue
            st = c["is_step"]; hum += ends(np.asarray(c["beat"])[st], np.asarray(c["t"])[st] + s["lag"] / 100, z, gap)
    print(table(hum, "human"))
    for tag in sys.argv[1:]:
        rows = []
        for sid in songs:
            sm = next(pathlib.Path(f"runs/eval_{tag}_test/{sid}").glob("*.sm"), None) if pathlib.Path(f"runs/eval_{tag}_test/{sid}").exists() else None
            if sm is None: continue
            # our steps on the HUMAN chart's beat numbers (its time -> beat map, the true bar lines), not on our own grid
            hc = max((c for c in songs[sid]["charts"] if c["slot"] <= 4), key=lambda c: len(c["t"]))
            ht, hb = np.asarray(hc["t"]) + songs[sid]["lag"] / 100, np.asarray(hc["beat"])
            for c in chart_json(sm)["charts"]:
                t = np.unique(np.round([n[0] for n in c["notes"]], 4)); t = t[(t >= ht[0]) & (t <= ht[-1])]
                rows += ends(np.round(np.interp(t, ht, hb) * 48) / 48, t, z_of(sid), gap)
        print(table(rows, "ours " + tag))
