"""What a group of packs holds, from data/charts/*.json (src/prep.py): are these full songs, charted through their down times?
For the pilot rule in NOTEBOOK ("Skye (5:35 pm)"). Per group: songs; audio length (median, share over 3 / 4 min); how
much of the song is charted (first to last step against the audio length); charts per song and which difficulties
(0 Beginner .. 4 Challenge) and levels; per chart: steps per second, longest rest, rests over 4 s and over 10 s per
chart, stray steps (nothing else within 2 s) per 100.
  python research/scratch/pack_profile.py name=pack,pack [...]      (pack ids, or a style name such as ddr_ac)"""
import sys, json, glob, numpy as np, collections

G = {a.split("=")[0]: a.split("=")[1].split(",") for a in sys.argv[1:]}
files = sorted(glob.glob("data/charts/*.json"))
for name, keys in G.items():
    songs = []
    for f in files:
        pid = f.rsplit("/", 1)[1].split("_")[0]
        if pid in keys or any(not k.isdigit() for k in keys):
            d = json.load(open(f))
            if pid in keys or d["style"] in keys: songs.append(d)
    L = np.array([d["seconds"] for d in songs]); cover, per_song, slots, levels, nps, rest, r4, r10, stray = [], [], collections.Counter(), [], [], [], [], [], []
    for d in songs:
        ch = [c for c in d["charts"] if c["slot"] <= 4 and c["n_steps"] >= 16]
        if not ch: continue
        per_song.append(len(ch))
        span = max(max(r[0] for r in c["rows"]) for c in ch) - min(min(r[0] for r in c["rows"]) for c in ch); cover.append(span / max(d["seconds"], 1))
        for c in ch:
            t = np.unique(np.round([r[0] for r in c["rows"] if "1" in r[2] or "2" in r[2]], 2))
            if len(t) < 2: continue
            g = np.diff(t); slots[c["slot"]] += 1; levels.append(c["meter"])
            nps.append(len(t) / (t[-1] - t[0])); rest.append(g.max()); r4.append((g > 4).sum()); r10.append((g > 10).sum())
            lone = (np.r_[np.inf, g] > 2) & (np.r_[g, np.inf] > 2); stray.append(lone.mean())
    print(f"{name}: {len(songs)} songs, audio median {np.median(L) / 60:.1f} min, over 3 min {100 * (L > 180).mean():.0f}%, over 4 min {100 * (L > 240).mean():.0f}%; "
          f"charted first-to-last step {100 * np.median(cover):.0f}% of the audio (85%+ on {100 * np.mean(np.array(cover) >= 0.85):.0f}% of songs)")
    print(f"   {np.mean(per_song):.1f} charts a song; difficulties " + " ".join(f"{k}:{slots[k]}" for k in range(5)) + f"; levels median {np.median(levels):.0f} (10-90%: {np.percentile(levels, 10):.0f}-{np.percentile(levels, 90):.0f})")
    print(f"   per chart: {np.median(nps):.1f} steps a second; longest rest median {np.median(rest):.1f} s (90%: {np.percentile(rest, 90):.1f}); rests over 4 s {np.mean(r4):.2f} a chart, over 10 s {np.mean(r10):.2f}, charts with one over 10 s {100 * np.mean(np.array(r10) > 0):.0f}%; stray steps {100 * np.mean(stray):.2f} per 100")
