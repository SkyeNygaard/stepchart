"""11-20: how sparse are charts in a song's quietest parts? Per chart: its steps a second in the quietest fifth of the
song's 5 s windows (generate.intensity), as a share of the chart's own pace (first step to last) - over the whole audio,
and over only the windows inside the chart's own span. Human charts (data/index.pkl) and stored test charts.
  python research/scratch/quiet_fifth.py dwn0 g6a now107s0"""
import sys, pickle, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
from generate import intensity
from preview import chart_json
S = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == "val"]; kept = {}

def arc(i):
    if i not in kept: kept[i] = intensity(np.asarray(np.load(f"data/feat/{i}.npy", mmap_mode="r"), np.float32))
    return kept[i]

def quiet(t, a):
    n = len(a) // 500; loud = np.array([a[k * 500:(k + 1) * 500].mean() for k in range(n)]); cnt = np.array([((t >= 5 * k) & (t < 5 * k + 5)).sum() for k in range(n)]) / 5.0
    pace = len(t) / max(t[-1] - t[0], 1.0); out = []
    for ks in (np.arange(n), np.arange(int(np.ceil(t[0] / 5)), int(t[-1] // 5))):          # the whole audio; windows wholly inside the chart
        if len(ks) < 5: out.append(np.nan); continue
        q = ks[np.argsort(loud[ks])[:max(len(ks) // 5, 1)]]; out.append(cnt[q].mean() / pace)
    return out

def show(name, rows):
    R = np.array(rows, float)
    if len(R): print(f"  {name:58s} n={len(R):4d} | quietest fifth of the whole audio: {100 * np.nanmedian(R[:, 0]):3.0f}% of the chart's pace (middle half {100 * np.nanpercentile(R[:, 0], 25):.0f}-{100 * np.nanpercentile(R[:, 0], 75):.0f}) | inside the chart's own span: {100 * np.nanmedian(R[:, 1]):3.0f}% ({100 * np.nanpercentile(R[:, 1], 25):.0f}-{100 * np.nanpercentile(R[:, 1], 75):.0f})")

H = {}
for s in S:
    if not pathlib.Path(f"data/feat/{s['id']}.npy").exists(): continue
    for c in s["charts"]:
        st = np.asarray(c["is_step"], bool)
        if c["slot"] > 4 or st.sum() < 40 or c.get("n_stops"): continue
        t = np.unique(np.asarray(c["t"], float)[st] + s["lag"] / 100); H.setdefault((s["style"], s["seconds"] > 180), []).append(quiet(t, arc(s["id"])))
print("human charts, validation songs:")
for (fam, long), rows in sorted(H.items()): show(f"{fam}, {'over 3 minutes' if long else 'up to 3 minutes'}", rows)
for tag in sys.argv[1:]:
    ours, hum = [], []
    for d in sorted(pathlib.Path(f"runs/eval_{tag}_val").iterdir()):
        sm = next(d.glob("*.sm"), None); s = next((s for s in S if s["id"] == d.name), None)
        if sm is None or s is None: continue
        gen = {c["meter"]: c for c in chart_json(sm)["charts"]}
        for c in s["charts"]:
            g = gen.get(c.get("level", c["meter"]))
            if c["slot"] > 4 or g is None: continue
            ours.append(quiet(np.unique(np.array([n[0] for n in g["notes"]], float)), arc(s["id"])))
            hum.append(quiet(np.unique(np.asarray(c["t"], float)[np.asarray(c["is_step"], bool)] + s["lag"] / 100), arc(s["id"])))
    print(f"test songs, {tag}:"); show("ours", ours); show("the human charts of the same songs and levels", hum)
