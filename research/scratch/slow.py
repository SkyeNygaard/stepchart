"""Slow songs read at their tracked tempo and at twice that: what changes? python slow.py <out dir> [key=value ...]"""
import sys, json, pathlib, numpy as np
sys.path.insert(0, "src")
from generate import make
from preview import chart_json
meta = json.load(open("runs/meta.json"))
for kv in sys.argv[2:]:
    k, v = kv.split("=", 1); meta[k] = json.loads(v) if v[0] in "0123456789[tfn-" else v
names = ["A Tale of 2 Citiez", "Wet Dreamz", "Change", "Deja Vu", "ELEMENT.", "No Role Modelz", "Numb", "Funkorama"]
files = [f for f in pathlib.Path("Music").rglob("*") if f.suffix.lower() in (".mp3", ".flac", ".ogg", ".wav", ".m4a") and any(n.lower() in f.name.lower() for n in names)]
print(len(files), "songs")
for f in sorted(files):
    row = []
    for tag, m in (("as tracked", dict(meta, double_below=80.0)), ("doubled", dict(meta, double_below=105.0))):
        i = make(f, out=f"{sys.argv[1]}/{tag.replace(' ', '_')}", meta=m); d = chart_json(next(pathlib.Path(i["folder"]).glob("*.sm"))); top = d["charts"][-1]
        t = np.array(sorted({n[0] for n in top["notes"]})); gaps = np.diff(t)
        row.append(f"{tag}: {i['bpm']:.0f} bpm, {len(i['charts'])} charts up to level {i['charts'][-1]['level']}, top chart {i['charts'][-1]['steps_per_second']:.1f} steps/s, {i['charts'][-1]['on_sound']:.0%} on a sound, fastest tenth of gaps {np.percentile(gaps, 10) * 1000:.0f} ms")
    print(f"  {i['title'][:26]:26s} " + " | ".join(row), flush=True)
