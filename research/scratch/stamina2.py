"""The same in seconds, so a slow song's sixteenths do not count as fast: longest run of steps less than 0.17 s apart (6 a second or
quicker), and most steps in any 2 s and any 8 s. Human official charts against our library (bar model, step by step). CPU."""
import sys, json, pickle, pathlib, numpy as np
sys.path.insert(0, "src")
from arrows import chart_arrays
from preview import chart_json
import flow
def stats(t):
    t = np.unique(np.round(np.asarray(t, float), 3)); fast = np.diff(t) < 0.17; best = cur = 0
    for f in fast:
        cur = cur + 1 if f else 0; best = max(best, cur)
    win = lambda w: int((np.searchsorted(t, t + w, "left") - np.arange(len(t))).max())
    return best + 1 if best else 0, win(2.0), win(8.0)
H = {}
for s in pickle.load(open("data/index.pkl", "rb")):
    if s["style"] != "ddr_ac" or s["split"] == "test": continue
    for c in s["charts"]:
        if c["slot"] > 4 or c["is_step"].sum() < 30 or not (1 <= c["meter"] <= 19): continue
        H.setdefault(c["meter"], []).append(stats(chart_arrays(c)["t"]))
O = {"bars": {}, "steps": {}}
for d in sorted(pathlib.Path("songs").iterdir()):
    if d.name.startswith("Blind") or d.name.endswith(("(drums)", "(vocals)")) or not (d / "info.json").exists(): continue
    cj = chart_json(next(d.glob("*.sm"))); ver = "steps" if d.name.endswith("(step by step)") else "bars"
    for c in cj["charts"]: O[ver].setdefault(c["meter"], []).append(stats(sorted({n[0] for n in c["notes"]})))
print("level | human: longest fast run typical / 90th / 95th | most steps in 2 s (95th) | in 8 s (95th) || ours, bar model: run typical / 90th, charts over the human 95th (run, 2 s, 8 s) || step by step: same")
lim = {}
for lv in range(4, 19):
    if lv not in H: continue
    h = np.array(H[lv]); p = lambda col, q: float(np.percentile(h[:, col], q)); lim[lv] = [p(0, 95), p(1, 95), p(2, 95)]; out = f"  {lv:2d} ({len(h):3d}) | {p(0, 50):3.0f} {p(0, 90):3.0f} {p(0, 95):3.0f} | {p(1, 95):3.0f} | {p(2, 95):3.0f}"
    for ver in ("bars", "steps"):
        o = np.array(O[ver].get(lv, [[0, 0, 0]])); out += f" || ({len(o):2d}) {np.median(o[:, 0]):3.0f} {np.percentile(o[:, 0], 90):4.0f}  {np.mean(o[:, 0] > lim[lv][0]):4.0%} {np.mean(o[:, 1] > lim[lv][1]):4.0%} {np.mean(o[:, 2] > lim[lv][2]):4.0%}"
    print(out)
json.dump({str(k): v for k, v in lim.items()}, open("/tmp/stamina_limits.json", "w"))
