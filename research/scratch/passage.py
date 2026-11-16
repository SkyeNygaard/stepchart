"""Steps per five seconds, per level, of a generated song folder: python passage.py <folder> [from] [to] [stems npz]"""
import sys, json, pathlib, numpy as np
sys.path.insert(0, "src")
from preview import chart_json
folder = sys.argv[1]; a, b = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (90, 185)
d = chart_json(next(pathlib.Path(folder).glob("*.sm"))); info = json.load(open(folder + "/info.json")); edges = np.arange(a, b + 1, 5)
print(folder.split("/")[-1], "| bpm", info["bpm"], "| style", info.get("style_code"), "| vocal-carried seconds", info.get("vocal_led_seconds"), "| on a sound:", [c["on_sound"] for c in info["charts"]])
print("   from second " + " ".join(f"{int(e):4d}" for e in edges[:-1]) + "   | whole chart steps/s | freezes")
for c in d["charts"]:
    t = np.array(sorted({n[0] for n in c["notes"]})); h = np.histogram(t, edges)[0]
    print(f"   level {c['meter']:2d}:    " + " ".join(f"{x:4d}" for x in h) + f"   | {len(t) / (t[-1] - t[0]):.1f} | {sum(1 for n in c['notes'] if n[3] > n[0])}")
c = d["charts"][-1]; print("   top level, freezes starting: " + " ".join(f"{x:4d}" for x in np.histogram([n[0] for n in c["notes"] if n[3] > n[0]], edges)[0]))
if len(sys.argv) > 4:
    k = np.load(sys.argv[4]); rise = k["rise"][:, 3]; zv = (rise - rise.mean()) / (rise.std() + 1e-6); st = np.flatnonzero((zv[1:-1] > 1) & (zv[1:-1] >= zv[:-2]) & (zv[1:-1] > zv[2:])) + 1
    for c in d["charts"][::3] + [d["charts"][-1]]:
        t = np.array(sorted({n[0] for n in c["notes"]})); t = t[(t >= 127) & (t < 145)]
        if len(t): print(f"   level {c['meter']:2d}: of its {len(t)} steps from 2:07 to 2:25, {np.mean([np.abs(st / 100 - x).min() <= 0.03 for x in t]):.0%} sit within 30 ms of a vocal sound start")
    t = sorted(n for n in d["charts"][-1]["notes"] if 143 <= n[0] < 148); print("   top level 143-148 s:", " ".join(f"{n[0]:.2f}{'h%.1f' % (n[3] - n[0]) if n[3] > n[0] else ''}" for n in t))
