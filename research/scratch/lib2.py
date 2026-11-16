"""The rebuilt library, both versions of every song: levels, steps on a sound, start and end, swung steps."""
import sys, json, pathlib, collections
import numpy as np
sys.path.insert(0, "src")
from preview import chart_json
from prep import logmel, decode
import bars
R = collections.defaultdict(list)
for d in sorted(pathlib.Path("songs").iterdir()):
    if not (d / "info.json").exists() or d.name.endswith(("(drums)", "(vocals)")): continue
    info = json.load(open(d / "info.json")); cj = chart_json(next(d.glob("*.sm"))); ver = "steps" if d.name.endswith("(step by step)") else "bars"
    z = bars.onset_z(logmel(decode(str(next(d.glob("*.ogg"))))), 10 ** 9); pk = np.flatnonzero(z > 1.0) / 100
    ch = cj["charts"]; hard = ch[-1]; t = np.array(sorted({n[0] for n in hard["notes"]})); q = np.array([n[2] for n in hard["notes"]])
    lv = [c["level"] for c in info["charts"]]; on = [c["on_sound"] for c in info["charts"]]
    R[ver].append(dict(name=d.name.replace(" (step by step)", ""), top=max(lv), n=len(lv), on_top=on[-1], stretch=sum(o < 0.75 for o in on), late=t[0] - pk[4], early=pk[-5] - t[-1],
                       trip=float(np.mean(q == 12)), secs=info["seconds"], whole=info.get("kept_from_original") == "whole song"))
B = {r["name"]: r for r in R["bars"]}; S = {r["name"]: r for r in R["steps"]}
print(f"{'song':28s} length | bar model: levels, charts, hardest on a sound, swung | step by step: levels, charts, hardest on a sound, odd positions | first step after music starts (bars / steps)")
for n in sorted(B):
    b, s = B[n], S.get(n)
    print(f"{n[:28]:28s} {b['secs']:4.0f} s | 1-{b['top']:2d}  {b['n']:2d}  {b['on_top']:4.0%}  {b['trip']:4.0%} | " + (f"1-{s['top']:2d}  {s['n']:2d}  {s['on_top']:4.0%}  {s['trip']:4.0%}" if s else "   (none)       ") + f" | {b['late']:5.1f} s / " + (f"{s['late']:5.1f} s" if s else "  -"))
for ver, rows in R.items():
    a = lambda k: np.array([r[k] for r in rows])
    print(f"\n{ver}: {len(rows)} songs, all whole: {all(a('whole'))}; hardest level lowest {a('top').min()}, middle {int(np.median(a('top')))}, highest {a('top').max()}; charts per song {a('n').mean():.1f}; "
          f"hardest chart on a sound: middle {np.median(a('on_top')):.0%}, lowest {a('on_top').min():.0%}; songs with a stretch level {np.mean(a('stretch') > 0):.0%}; "
          f"first step after the music starts: middle {np.median(a('late')):.1f} s, over 10 s on {np.mean(a('late') > 10):.0%}; last step before the music ends: middle {np.median(a('early')):.1f} s, over 10 s on {np.mean(a('early') > 10):.0%}; "
          f"songs whose hardest chart has 5%+ swung/odd steps: {np.mean(a('trip') >= 0.05):.0%}")
