"""Are a stamina limit and the start/end rule needed? (NOTEBOOK 11-19, "Rule tests", M1 and M2.) Full validation songs as
the product writes them (runs/slow_<tag>/, research/scratch/slow_songs.py: the 2 s lead-in on, start and end from the
writer's own hearing), against the human charts of the same songs.
M1: per level group, the share of charts whose longest run of steps under 0.17 s apart, or whose most steps in any
8 s, is over the level's human limit (runs/meta.json "stamina": what 95% of official charts of that level stay within).
M2: first and last step against the human chart of the same song nearest in level (seconds; medians and 10-90%).
  python research/scratch/stamina_ends.py [tag=f10dr5]"""
import sys, json, pickle, pathlib
sys.path[:0] = ["src"]
import numpy as np
from preview import chart_json
from generate import stamina
from place import usable

tag = sys.argv[1] if len(sys.argv) > 1 else "f10dr5"
meta = json.load(open("runs/meta.json")); lim = meta["stamina"]
over = lambda t, L: (lambda r, p: r > lim["run"][L - 1] or p > lim["per8"][L - 1])(*stamina(t))
songs = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
lv = lambda c: c.get("level", c["meter"])
human_t = lambda s, c: np.asarray(c["t"], float)[c["is_step"]] + s["lag"] / 100
ours, ends = {}, []
for f in sorted(pathlib.Path(f"runs/slow_{tag}").glob("*/*.sm")):
    s = songs[f.parent.name]; hc = [c for c in s["charts"] if c["slot"] < 5 and 1 <= lv(c) <= 19]
    for c in chart_json(f)["charts"]:
        t = np.array(sorted({n[0] for n in c["notes"]}))
        if len(t) < 8:
            continue
        ours.setdefault(c["meter"], []).append(over(t, c["meter"]))
        if hc:
            h = human_t(s, min(hc, key=lambda x: abs(lv(x) - c["meter"])))
            ends.append((t[0] - h[0], t[-1] - h[-1], h[0]))
hum = {}
for s in songs.values():
    if s["split"] == "val" and usable(s) and s["style"] == "ddr_ac":     # the limits are from official arcade charts
        for c in s["charts"]:
            if c["slot"] < 5 and 1 <= lv(c) <= 19 and c["is_step"].sum() >= 8:
                hum.setdefault(lv(c), []).append(over(human_t(s, c), lv(c)))
print(f"{tag}: {sum(len(v) for v in ours.values())} charts of {len(list(pathlib.Path(f'runs/slow_{tag}').glob('*/*.sm')))} full validation songs")
print("M1 share of charts over the level's human stamina limit (longest fast run or busiest 8 s), ours | human arcade charts of the validation songs:")
for L in sorted(ours):
    print(f"  level {L:2d}: {np.mean(ours[L]):.3f} ({len(ours[L])}) | {np.mean(hum.get(L, [np.nan])):.3f} ({len(hum.get(L, []))})")
e = np.array(ends); q = lambda x: f"median {np.median(x):+.1f} s, 10-90% {np.percentile(x, 10):+.1f} to {np.percentile(x, 90):+.1f}"
print(f"M2 first step against the human chart's: {q(e[:, 0])} | last step: {q(e[:, 1])} | the human chart's first step: median {np.median(e[:, 2]):.1f} s")
