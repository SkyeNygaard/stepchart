"""11-20: is "our density follows the song's loudness less than a human's" about the MIDDLE of the song, or about where
charts start and end? For stored test charts (runs/eval_<tag>_val, the 62 validation cut songs) flow.music_fit is worked
out twice: on all of a chart's steps (must reproduce the stored number: the round-trip check), and on only the steps
inside the human chart's own span (first human step .. last human step). Human charts the same way (unchanged by it).
  python research/scratch/span_fit.py dwn0 g6a e6a now106s0 now107s0"""
import sys, json, pickle, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
from flow import music_fit
from generate import audible, intensity
from preview import chart_json
KI, KS = "steps per 10 s follow the song's intensity (-1..1)", "steps per 10 s: spread (std / mean)"
songs = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
lv = lambda c: c.get("level", c["meter"]); kept = {}

def song(i):
    if i not in kept:
        mel = np.asarray(np.load(f"data/feat/{i}.npy", mmap_mode="r"), np.float32); kept[i] = (audible(mel), intensity(mel))
    return kept[i]

for tag in sys.argv[1:]:
    stored = {(r["id"], r["slot"]): r for r in json.load(open(f"runs/endtoend_val_t2_{tag}.json"))["charts"]}
    rows = []
    for d in sorted(pathlib.Path(f"runs/eval_{tag}_val").iterdir()):
        sm = next(d.glob("*.sm"), None)
        if sm is None or d.name not in songs: continue
        s = songs[d.name]; gen = {c["meter"]: c for c in chart_json(sm)["charts"]}; heard, arc = song(d.name)
        for c in s["charts"]:
            g = gen.get(lv(c))
            if c["slot"] > 4 or g is None or (s["id"], c["slot"]) not in stored: continue
            h = np.asarray(c["t"], float)[np.asarray(c["is_step"], bool)] + s["lag"] / 100; t = np.unique(np.array([n[0] for n in g["notes"]], float))
            inside = t[(t >= h[0] - 0.02) & (t <= h[-1] + 0.02)]
            if len(inside) < 8: continue
            full, cut, hum = music_fit(t, heard, arc), music_fit(inside, heard, arc), music_fit(h, heard, arc)
            rows.append((c["slot"], full[KI], cut[KI], hum[KI], full[KS], cut[KS], hum[KS], stored[(s["id"], c["slot"])]["critic"]["gen"][KI], h[0] - t[0], t[-1] - h[-1], len(t) - len(inside), len(t)))
    R = np.array(rows, float); print(f"== {tag}: {len(R)} charts; round trip: stored vs recomputed 'follows loudness', largest difference {np.nanmax(np.abs(R[:, 1] - R[:, 7])):.4f}")
    print(f"   our chart starts {np.median(R[:, 8]):.1f} s before the human's (median) and ends {np.median(R[:, 9]):.1f} s after; steps outside the human's span: {100 * R[:, 10].sum() / R[:, 11].sum():.1f}% of all steps")
    print(f"   ends (12-04): distance from the human's last step, median {np.median(np.abs(R[:, 9])):.1f} s; within 2 s of it {100 * np.mean(np.abs(R[:, 9]) <= 2):.0f}% of charts; over 5 s after it {100 * np.mean(R[:, 9] > 5):.0f}%, over 5 s before {100 * np.mean(R[:, 9] < -5):.0f}%")
    for nm, m in (("up to Medium", R[:, 0] <= 2), ("Hard up", R[:, 0] >= 3)):
        f = lambda j: np.nanmean(R[m, j])
        print(f"   {nm:12s} follows loudness: whole chart {f(1):.3f} | inside the human's span {f(2):.3f} | human {f(3):.3f}     spread: whole {f(4):.3f} | inside {f(5):.3f} | human {f(6):.3f}")
