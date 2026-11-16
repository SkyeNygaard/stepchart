"""Where does the top chart leave 8 s or more without steps while clear sounds keep starting? Bar-model library. CPU."""
import sys, json, pathlib, numpy as np
sys.path.insert(0, "src")
from preview import chart_json
from prep import logmel, decode
from generate import intensity
import bars
tot = []
for d in sorted(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "songs").iterdir()):
    if d.name.startswith("Blind") or not (d / "info.json").exists() or d.name.endswith(("(drums)", "(vocals)", "(step by step)")): continue
    info = json.load(open(d / "info.json")); mel = logmel(decode(str(next(d.glob("*.ogg"))))); total = info["seconds"]; z = bars.onset_z(mel, int(total * 100)); arc = intensity(mel)
    cj = chart_json(next(d.glob("*.sm"))); out = []
    for c in (cj["charts"][-1],):
        t = np.sort(np.array(sorted({n[0] for n in c["notes"]}))); pk = np.flatnonzero((z[1:-1] > 1.0) & (z[1:-1] >= z[:-2]) & (z[1:-1] > z[2:])) / 100
        edges = np.r_[0.0, t, total]
        for a, b in zip(edges[:-1], edges[1:]):
            if b - a >= 8 and ((pk > a + 1) & (pk < b - 1)).sum() >= (b - a - 2):
                out.append((a, b, float(arc[int(a * 100):int(b * 100)].mean())))
    dead = sum(b - a for a, b, _ in out) / total; tot.append(dead)
    if out: print(f"  {d.name[:28]:28s} {dead:4.0%} of {total:3.0f} s: " + ", ".join(f"{int(a) // 60}:{int(a) % 60:02d}-{int(b) // 60}:{int(b) % 60:02d} (intensity {i:+.1f})" for a, b, i in out))
print(f"{len(tot)} songs; over 10% of the song on {np.mean(np.array(tot) > 0.1):.0%}; typical {np.median(tot):.0%}")
