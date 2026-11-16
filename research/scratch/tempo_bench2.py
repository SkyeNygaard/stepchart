"""Songs the tempo stage calls steady, whose human chart has one steady tempo: how often is our grid still poor, and would the audio search fix it? CPU."""
import sys, numpy as np, time
sys.path.insert(0, "src")
from place import index, usable, ROOT
from packs import FANMIX
from chart import tempo_map, onset_strength, steady_from_audio, on_sixteenths, Grid, GRID_SHIFT
def human_on(grid, t): return float(np.mean(np.abs(grid.time_at(np.round(grid.beat_at(t) * 4) / 4) - t) < 0.015))
rows = []; t0 = time.time(); rng = np.random.default_rng(0)
S = [s for s in index() if usable(s) and s["pack"] not in FANMIX and (ROOT / "beats" / f"{s['id']}.npz").exists()]
for s in [S[i] for i in rng.permutation(len(S))[:1500]]:
    cs = [c for c in s["charts"] if c["slot"] <= 4 and c["is_step"].sum() >= 16 and c["bpm_min"] == c["bpm_max"] and not c["n_bpm_changes"] and not c["n_stops"]]
    if not cs: continue
    b = np.load(ROOT / "beats" / f"{s['id']}.npz"); on = onset_strength(np.asarray(np.load(ROOT / "feat" / f"{s['id']}.npy", mmap_mode="r")))
    g, i = tempo_map(b["beats"], b["downbeats"], onset=on)
    if not i["steady"] or i.get("steady_from"): continue
    c = max(cs, key=lambda c: c["slot"]); t = np.asarray(c["t"])[np.asarray(c["is_step"])] + s["lag"] / 100
    z = (on - on.mean()) / (on.std() + 1e-6); h = human_on(g, t); row = [h, on_sixteenths(z, g), np.nan, np.nan, s["seconds"]]
    if h < 0.8:
        cand = steady_from_audio(z, np.asarray(b["beats"], float) + GRID_SHIFT)
        if cand:
            a = Grid([0.0, 4.0], [cand[0], cand[0] + 4 * cand[1]]); row[2:4] = [human_on(a, t), on_sixteenths(z, a)]
    rows.append(row)
r = np.array(rows); bad = r[:, 0] < 0.8; print(f"{len(r)} steady-verdict songs with a steady human chart ({time.time() - t0:.0f} s): human steps on our 16th lines: typical {np.median(r[:, 0]):.0%}; under 80% on {bad.mean():.1%} of songs, under 50% on {np.mean(r[:, 0] < 0.5):.1%}")
if bad.sum():
    k = r[bad]; ok = ~np.isnan(k[:, 2]); k = k[ok]
    print(f"  of those {bad.sum()}: the audio-search grid gets the human's steps to 80%+ on {np.mean(k[:, 2] >= 0.8):.0%}; our rule (sounds on its lines at least as often) would pick it on {np.mean(k[:, 3] >= k[:, 1]):.0%}; when picked: {k[k[:, 3] >= k[:, 1], 0].mean():.0%} -> {k[k[:, 3] >= k[:, 1], 2].mean():.0%}, worse by 5+ points on {np.mean((k[:, 2] - k[:, 0])[k[:, 3] >= k[:, 1]] < -0.05):.0%}")
