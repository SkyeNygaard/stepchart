"""Library summary: per song the levels written, the style drawn, and how many steps sit on a sound. CPU only."""
import sys, json, pathlib, collections
import numpy as np
sys.path.insert(0, "src")
import generate as G
from preview import chart_json
from prep import logmel, decode
from library import STYLE

bands = collections.defaultdict(list); tops = []; styles = collections.Counter()
for d in sorted(pathlib.Path("songs").iterdir()):
    if not (d / "info.json").exists(): continue
    info = json.load(open(d / "info.json")); sm = next(d.glob("*.sm"), None); ogg = next(d.glob("*.ogg"), None)
    if not sm or not ogg: continue
    ev = G.audible(logmel(decode(str(ogg)))); charts = chart_json(sm)["charts"]
    on = []
    for c in charts:
        t = np.array(sorted({n[0] for n in c["notes"]})); s = ev[np.clip(np.round(t * 100).astype(int), 0, len(ev) - 1)].mean()
        on.append(s); bands["1-6" if c["meter"] <= 6 else "7-12" if c["meter"] <= 12 else "13+"].append(s)
    lv = [c["meter"] for c in charts]; tops.append(max(lv)); styles[STYLE[info.get("style_code") or 0]] += 1
    print(f"{d.name[:34]:34s} levels {min(lv):2d}-{max(lv):2d} ({len(lv):2d} charts)  hardest on a sound {on[-1]:4.0%}  {STYLE[info.get('style_code') or 0]}")
print(f"\n{len(tops)} songs; hardest level per song: lowest {min(tops)}, middle {int(np.median(tops))}, highest {max(tops)}")
for b in ("1-6", "7-12", "13+"):
    if bands[b]: print(f"levels {b}: {len(bands[b])} charts, steps on a sound: average {np.mean(bands[b]):.0%}, lowest {np.min(bands[b]):.0%}")
print("styles:", dict(styles))
