"""The rebuilt library, bar-model version: levels, steps on a sound, songs where the vocal carried a stretch, and how closely the top chart's density follows the song's intensity. CPU."""
import sys, json, pathlib, hashlib, numpy as np
sys.path.insert(0, "src")
from preview import chart_json
from prep import decode, logmel
from generate import intensity
rows = []
for d in sorted(pathlib.Path("songs").iterdir()):
    if d.name.startswith("Blind") or "(" in d.name and d.name.endswith(")") or not (d / "info.json").exists(): continue
    info = json.load(open(d / "info.json")); og = next(d.glob("*.ogg")); cj = chart_json(next(d.glob("*.sm"))); ch = info["charts"]
    arc = intensity(logmel(decode(og))); T = len(arc); W = 10; link = []
    for c in (cj["charts"][len(cj["charts"]) // 2], cj["charts"][-1]):
        t = np.array(sorted({n[0] for n in c["notes"]})); win = [s for s in range(0, T // 100 - W + 1, W) if s + W > t[0] and s < t[-1]]
        dens = np.array([((t >= s) & (t < s + W)).sum() for s in win], float); I = np.array([arc[s * 100:(s + W) * 100].mean() for s in win])
        link.append((np.corrcoef(I, dens)[0, 1] if len(win) > 4 and dens.std() > 0 else np.nan, dens.std() / max(dens.mean(), 1e-6)))
    rows.append(dict(name=d.name, top=ch[-1]["level"], n=len(ch), on=ch[-1]["on_sound"], stretch=sum(c["on_sound"] < 0.75 for c in ch), led=info.get("vocal_led_lines", 0) or 0, bpm=info["bpm"],
                     link=link[1][0], contrast=link[1][1], link_mid=link[0][0]))
    print(f"{d.name[:30]:30s} {info['bpm']:6.1f} bpm  {len(ch):2d} charts up to level {ch[-1]['level']:2d}  top chart on a sound {ch[-1]['on_sound']:4.0%}  carried lines {rows[-1]['led']:4d}  density follows intensity: middle level {link[0][0]:+.2f}, top {link[1][0]:+.2f} (contrast {link[1][1]:.2f})")
a = lambda k: np.array([r[k] for r in rows], float)
print(f"\n{len(rows)} songs. Hardest level per song: lowest {int(a('top').min())}, typical {int(np.median(a('top')))}, highest {int(a('top').max())}; charts per song {a('n').mean():.1f}; hardest chart on a sound: typical {np.median(a('on')):.0%}; "
      f"songs with a stretch level {np.mean(a('stretch') > 0):.0%}; songs with a stretch the vocal carries {int((a('led') > 0).sum())}; density follows intensity (10 s windows): typical {np.nanmedian(a('link')):+.2f} at the top level, "
      f"{np.nanmedian(a('link_mid')):+.2f} at a middle level; contrast between windows typical {np.nanmedian(a('contrast')):.2f}")
