"""The audio-based steadiness rule against human charts: every song the old rule calls wandering, all splits (the tempo stage is not trained). CPU."""
import sys, numpy as np, pathlib, time
sys.path.insert(0, "src")
from place import index, usable, ROOT
from packs import FANMIX
from chart import tempo_map, onset_strength, GRID_SHIFT
def human_on(grid, t):          # share of the human chart's steps within 15 ms of one of our 16th lines
    return float(np.mean(np.abs(grid.time_at(np.round(grid.beat_at(t) * 4) / 4) - t) < 0.015))
rows = []; n = 0; t0 = time.time()
for s in index():
    f = ROOT / "beats" / f"{s['id']}.npz"
    if not usable(s) or s["pack"] in FANMIX or not f.exists(): continue
    b = np.load(f); n += 1
    old, io = tempo_map(b["beats"], b["downbeats"])
    if io["steady"]: continue
    cs = [c for c in s["charts"] if c["slot"] <= 4 and c["is_step"].sum() >= 16]
    if not cs: continue
    c = max(cs, key=lambda c: c["slot"]); on = onset_strength(np.asarray(np.load(ROOT / "feat" / f"{s['id']}.npy", mmap_mode="r")))
    new, i = tempo_map(b["beats"], b["downbeats"], onset=on)
    t = np.asarray(c["t"])[np.asarray(c["is_step"])] + s["lag"] / 100
    truly = c["bpm_min"] == c["bpm_max"] and not c["n_bpm_changes"] and not c["n_stops"]
    rows.append((i["steady"], truly, human_on(old, t), human_on(new, t), abs(i["bpm"] - c["bpm_max"]) < 0.6 or abs(i["bpm"] - 2 * c["bpm_max"]) < 1.2 or abs(2 * i["bpm"] - c["bpm_max"]) < 0.6, s["id"]))
r = np.array([(a, b, c, d, e) for a, b, c, d, e, _ in rows], float)
print(f"{n} songs; the old rule calls {len(r)} wandering ({len(r) / n:.1%}); took {time.time() - t0:.0f} s")
for name, m in (("human chart has one steady tempo", r[:, 1] == 1), ("human chart has tempo changes or stops", r[:, 1] == 0)):
    sw = m & (r[:, 0] == 1); st = m & (r[:, 0] == 0)
    print(f"  {name}: {m.sum()} songs; new rule makes {sw.sum()} steady, leaves {st.sum()}")
    if sw.sum():
        d = r[sw, 3] - r[sw, 2]
        print(f"     switched: human steps on our 16th lines {r[sw, 2].mean():.0%} -> {r[sw, 3].mean():.0%}; better by 5+ points on {np.mean(d > 0.05):.0%}, worse by 5+ points on {np.mean(d < -0.05):.0%}; tempo equals the human's (or half/double) on {r[sw, 4].mean():.0%}")
    if st.sum():
        print(f"     left wandering: human steps on our 16th lines {r[st, 2].mean():.0%}")
worst = sorted(rows, key=lambda x: x[3] - x[2])[:5]
print("  largest losses among switched:", [(w[5], f"{w[2]:.0%}->{w[3]:.0%}", "steady" if w[1] else "changes") for w in worst if w[0]])
