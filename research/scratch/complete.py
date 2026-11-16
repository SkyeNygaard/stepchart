"""Completeness checks, CPU only: sync of library songs, stretches with sound but no steps, lonely steps (ours vs human), and what human charts contain that ours never do."""
import sys, json, pathlib, collections
import numpy as np
sys.path.insert(0, "src")
from preview import chart_json
from prep import logmel, decode
from place import index, usable, song_inputs
import bars

def gaps(t, z, total):
    """(share of the song's seconds that lie in step-free stretches of 8 s+ in which clear sounds keep starting, lonely steps per 100 steps)"""
    t = np.sort(np.asarray(t)); pk = np.flatnonzero((z[1:-1] > 1.0) & (z[1:-1] >= z[:-2]) & (z[1:-1] > z[2:])) / 100
    edges = np.r_[0.0, t, total]; dead = 0.0
    for a, b in zip(edges[:-1], edges[1:]):
        if b - a >= 8 and ((pk > a + 1) & (pk < b - 1)).sum() >= (b - a - 2):      # at least one clear sound start a second
            dead += b - a
    d = np.diff(t); lonely = np.sum((np.r_[99, d] > 4) & (np.r_[d, 99] > 4))
    return dead / total, 100 * lonely / max(len(t), 1)

print("== library songs (hardest chart of each version)")
rows = collections.defaultdict(list)
for d in sorted(pathlib.Path("songs").iterdir()):
    if not (d / "info.json").exists() or d.name.endswith(("(drums)", "(vocals)")): continue
    info = json.load(open(d / "info.json")); ver = "steps" if d.name.endswith("(step by step)") else "bars"
    cj = chart_json(next(d.glob("*.sm"))); z = bars.onset_z(logmel(decode(str(next(d.glob("*.ogg"))))), int(info["seconds"] * 100))
    t = sorted({n[0] for n in cj["charts"][-1]["notes"]}); dead, lonely = gaps(t, z, info["seconds"])
    c = info["charts"][-1]; rows[ver].append((d.name.replace(" (step by step)", ""), dead, lonely, c["sync_shift_ms"], c["sync_sharpness"], info["steady"], info["bpm"], info.get("on_grid_share", 1)))
for ver in ("bars", "steps"):
    a = rows[ver]; print(f"{ver}: sound but no steps for 8 s+: typical song {np.median([r[1] for r in a]):.0%} of its length, worst {max(r[1] for r in a):.0%}; over 10% of the song on {np.mean([r[1] > 0.1 for r in a]):.0%} of songs; lonely steps per 100: {np.mean([r[2] for r in a]):.2f}")
print("songs sorted by how sharply the steps sit on the sounds (bar-model version; low = suspicious grid):")
for r in sorted(rows["bars"], key=lambda r: r[4])[:12]:
    print(f"   {r[0][:28]:28s} sharpness {r[4]:4.1f}  shift {r[3]:+4d} ms  tempo {r[6]:7.3f} {'steady' if r[5] else 'WANDERS'}  beats on grid {r[7]:.0%}  unstepped-with-sound {r[1]:.0%}")
print(f"   ... typical sharpness {np.median([r[4] for r in rows['bars']]):.1f}; steady songs {np.median([r[4] for r in rows['bars'] if r[5]]):.1f}, wandering {np.median([r[4] for r in rows['bars'] if not r[5]] or [0]):.1f} ({sum(not r[5] for r in rows['bars'])} songs)")

print("== human charts (validation songs, hardest chart of each)")
H = []; kinds = collections.Counter(); n = 0; keys = None
for s in index():
    if s["split"] not in ("val",) or not usable(s): continue
    cs = [c for c in s["charts"] if c["slot"] <= 4 and c["is_step"].sum() >= 16]
    if not cs: continue
    keys = keys or sorted(cs[0].keys())
    c = max(cs, key=lambda c: c["slot"]); mel, _ = song_inputs(s); total = mel.shape[0] / 100
    z = bars.onset_z(mel, mel.shape[0]); t = c["t"][c["is_step"]] + s["lag"] / 100
    H.append(gaps(t, z, total) + (total,))
print(f"human: sound but no steps for 8 s+: typical song {np.median([h[0] for h in H]):.0%} of its length; over 10% on {np.mean([h[0] > 0.1 for h in H]):.0%} of songs; lonely steps per 100: {np.mean([h[1] for h in H]):.2f}; song length typical {np.median([h[2] for h in H]):.0f} s ({len(H)} songs)")
print("fields kept per human chart:", keys)
