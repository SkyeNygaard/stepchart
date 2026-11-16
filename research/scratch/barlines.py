"""Do our bar lines fall where the human chart's do? For every kept song: the human chart's steps placed on the human
grid and on OUR grid; the shift (in 48ths of a bar) that best lines the two up says how our bar lines sit against the
human's: 0 = the same, 12/24/36 = one, two, three beats off, 6 = half a beat (the tracker on the off-beat).
python barlines.py <split>:<kept folder> [...]"""
import sys, collections, numpy as np
sys.path.insert(0, "src"); sys.path.insert(0, sys.argv[0].rsplit("/", 1)[0])
import pipe_critic as pc
for spec in sys.argv[1:]:
    split, folder = spec.split(":", 1)
    import critic, pickle, json, pathlib
    from arrows import chart_arrays
    from preview import chart_json
    rc = critic.rows_charts(split); dirs = {json.load(open(d / "info.json"))["title"]: d for d in pathlib.Path(folder).iterdir() if (d / "info.json").exists()}
    seen, out = set(), []
    for r, s, c in rc:
        if s["id"] in seen or s["id"] not in dirs or c["slot"] < 2: continue          # one chart a song, Medium or harder (enough steps)
        seen.add(s["id"]); cj = chart_json(next(dirs[s["id"]].glob("*.sm"))); bt = np.array([b[0] for b in cj["beats"]]); a = chart_arrays(c)
        ours = np.interp(a["t"] + s["lag"] / 100, bt, np.arange(len(bt))); hum = a["beat"]
        ratio = float(np.median(np.diff(ours)[np.diff(hum) > 0] / np.diff(hum)[np.diff(hum) > 0]))            # our beats per human beat
        ho = np.bincount(np.round(hum * 12).astype(int) % 48, minlength=48).astype(float); oo = np.bincount(np.round(ours * 12).astype(int) % 48, minlength=48).astype(float)
        on = float(np.mean(np.abs(ours * 12 - np.round(ours * 12)) < 0.25))               # the human's steps that land on a position of our grid
        d = (ours - hum * ratio); d = d[np.abs(ratio - 1) < 0.02] if abs(ratio - 1) < 0.02 else np.array([])
        shift = float(np.median(d)) if len(d) else np.nan                                 # our beat number minus the human's
        out.append((s["id"], ratio, on, shift))
    R = np.array([o[1] for o in out]); same = np.abs(R - 1) < 0.02
    print(f"{spec}: {len(out)} songs. Our tempo = the human's on {same.mean():.0%}; twice {np.mean(np.abs(R - 2) < 0.04):.0%}; half {np.mean(np.abs(R - 0.5) < 0.01):.0%}; other {np.mean(~same & (np.abs(R - 2) >= 0.04) & (np.abs(R - 0.5) >= 0.01)):.0%}")
    sh = np.array([o[3] for o in out])[same]; frac = (sh % 1 + 0.5) % 1 - 0.5; beat = np.round(sh - frac).astype(int) % 4
    print(f"  same-tempo songs ({same.sum()}): our beat lines within a 48th of a beat of the human's on {np.mean(np.abs(frac) < 1 / 48 + 1e-9):.0%}, half a beat off on {np.mean(np.abs(np.abs(frac) - 0.5) < 0.05):.0%}")
    print("  ... and our BAR line against the human's (beats off, of songs with matching beat lines):", {int(k): f"{v / max((np.abs(frac) < 0.05).sum(), 1):.0%}" for k, v in sorted(collections.Counter(beat[np.abs(frac) < 0.05].tolist()).items())})
    print(f"  the human chart's steps that land on a 48th of our grid (within a quarter of one), typical song: {np.median([o[2] for o in out]):.0%}; songs under 90%: {np.mean(np.array([o[2] for o in out]) < 0.9):.0%}")
