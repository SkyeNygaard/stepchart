"""A stamina budget read off human charts: per level, how long is the longest run of fast notes (16ths or quicker), and how many fast
notes fit in the busiest 4 beats and 16 beats? Human official charts against our library (bar model). CPU."""
import sys, json, pickle, pathlib, numpy as np
sys.path.insert(0, "src")
from arrows import chart_arrays
from preview import chart_json
import flow
def stats(beat):
    pos = np.round(np.asarray(beat) * 48).astype(int); pos = np.unique(pos); gap = np.diff(pos) / 48; fast = gap <= 0.26
    best = cur = 0
    for f in fast:
        cur = cur + 1 if f else 0; best = max(best, cur)
    fp = pos[1:][fast]                                           # positions of fast steps
    win = lambda w: int(max((np.searchsorted(fp, fp + w * 48, "left") - np.arange(len(fp))).max(), 0)) if len(fp) else 0
    return best + 1 if len(gap) else 0, win(4), win(16)
H = {}
for s in pickle.load(open("data/index.pkl", "rb")):
    if s["style"] != "ddr_ac" or s["split"] == "test": continue
    for c in s["charts"]:
        if c["slot"] > 4 or c["is_step"].sum() < 30 or not (1 <= c["meter"] <= 19): continue
        H.setdefault(c["meter"], []).append(stats(chart_arrays(c)["beat"]))
O = {}
for d in sorted(pathlib.Path("songs").iterdir()):
    if d.name.endswith(")") and ("(step by step)" in d.name or "(drums)" in d.name or "(vocals)" in d.name) or not (d / "info.json").exists(): continue
    cj = chart_json(next(d.glob("*.sm")))
    for c in cj["charts"]:
        ts, beat, state = flow.from_notes(cj, c); O.setdefault(c["meter"], []).append(stats(beat))
print("level | human charts: longest fast run - typical, 90th, 95th percentile | most fast notes in 4 beats (95th) | in 16 beats (95th) || ours: longest run typical, 90th | charts over the human 95th: run, 4 beats, 16 beats")
lim = {}
for lv in range(5, 19):
    if lv not in H: continue
    h = np.array(H[lv]); p = lambda col, q: float(np.percentile(h[:, col], q)); lim[lv] = [p(0, 95), p(1, 95), p(2, 95)]
    o = np.array(O.get(lv, [[0, 0, 0]]))
    print(f"  {lv:2d} ({len(h):3d}) | {p(0, 50):4.0f} {p(0, 90):4.0f} {p(0, 95):4.0f} | {p(1, 95):4.0f} | {p(2, 95):4.0f} || ({len(o):2d}) {np.median(o[:, 0]):4.0f} {np.percentile(o[:, 0], 90):4.0f} | {np.mean(o[:, 0] > lim[lv][0]):4.0%} {np.mean(o[:, 1] > lim[lv][1]):4.0%} {np.mean(o[:, 2] > lim[lv][2]):4.0%}")
json.dump({str(k): v for k, v in lim.items()}, open("/tmp/stamina_limits.json", "w"))
