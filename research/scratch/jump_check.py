"""Does the beat-jump correction help where it fires? Every indexed song with kept beats and features that we read as
steady: where chart.jump() finds a jump, the share of the HUMAN chart's steps within 20 ms of one of our 16th-note
lines, without the correction and with it. python jump_check.py [max songs]   (chart_old.py beside this file, if
there, is the detector before 11:40 and is run for comparison)"""
import sys, pickle, pathlib, importlib.util, numpy as np
sys.path.insert(0, "src")
import chart
old = None
po = pathlib.Path(sys.argv[0]).with_name("chart_before_1140.py")
if po.exists():
    spec = importlib.util.spec_from_file_location("chart_old", po); old = importlib.util.module_from_spec(spec); spec.loader.exec_module(old)
n = int(sys.argv[1]) if len(sys.argv) > 1 else 10 ** 9
songs = [s for s in pickle.load(open("data/index.pkl", "rb")) if abs(s["lag"]) <= 7 and s["lag_z"] >= 2.5 and pathlib.Path(f"data/beats/{s['id']}.npz").exists() and pathlib.Path(f"data/feat/{s['id']}.npy").exists()]
rng = np.random.default_rng(0); songs = [songs[i] for i in rng.permutation(len(songs))[:n]]
def fit(grid, s):
    c = max(s["charts"], key=lambda c: len(c["t"])); t = c["t"].astype(float) + s["lag"] / 100
    return float(np.mean(np.abs(grid.time_at(np.round(grid.beat_at(t) * 4) / 4) - t) < 0.02)), len(t)
tot = dict(songs=0, steady=0, steady_h=0); rows = {"new": [], "old": []}
for s in songs:
    b = np.load(f"data/beats/{s['id']}.npz")
    if len(b["beats"]) < 16: continue
    on = chart.onset_strength(np.load(f"data/feat/{s['id']}.npy", mmap_mode="r")); tot["songs"] += 1
    human_steady = not s["charts"][0]["n_bpm_changes"] and not s["charts"][0]["n_stops"]
    for name, mod in (("new", chart), ("old", old)):
        if mod is None: continue
        keep = mod.jumped; mod.jumped = lambda g, z, t0, p, info: (g, info); g0, i0 = mod.tempo_map(b["beats"], b["downbeats"], onset=on); mod.jumped = keep
        if not i0["steady"]: continue
        if name == "new": tot["steady"] += 1; tot["steady_h"] += human_steady
        g1, i1 = mod.tempo_map(b["beats"], b["downbeats"], onset=on)
        if i1.get("jump"):
            f0, f1 = fit(g0, s)[0], fit(g1, s)[0]
            rows[name].append((s["id"], s["split"], "steady" if human_steady else "changes", i1["bpm"], i1["jump"], round(f0, 3), round(f1, 3)))
print(f"{tot['songs']} songs; we read {tot['steady']} as steady ({tot['steady_h']} of them steady in the human chart too)")
for name in ("old", "new"):
    R = rows[name]
    if not R and name == "old" and old is None: continue
    print(f"detector {name}: fires on {len(R)} | where the human chart is steady: {sum(r[2] == 'steady' for r in R)} | human steps on our 16th lines, without -> with: mean {np.mean([r[5] for r in R]) if R else float('nan'):.3f} -> {np.mean([r[6] for r in R]) if R else float('nan'):.3f}; better {sum(r[6] > r[5] + 0.01 for r in R)}, worse {sum(r[6] < r[5] - 0.01 for r in R)}")
    for r in R: print("   ", r)
