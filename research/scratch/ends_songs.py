"""Skye's two songs with an intro / ending complaint, written three ways (NOTEBOOK 11-17, "Plan: let f6 decide where
charts start and end"): today (the timing network says where charts start and end), fill_ends=hearing (the writer's
own listening layers), fill_ends=song (the whole song). Per version and song, over its 19 levels: steps in near-silence
(more than 15 dB below the song's typical level, 0.5 s smoothed, as rest_measures.py) in the song's first and last 30 s,
the median first and last step, and all steps in near-silence. Processor; charts to a temporary folder.
  python research/scratch/ends_songs.py"""
import sys, json, tempfile, pathlib, numpy as np, torch
sys.path.insert(0, "src")
import generate
from prep import decode, logmel
from preview import chart_json

SONGS = {"Wesley's Theory": "Music/Kendrick Lamar -To Pimp a Butterfly (2015) [WEB]/01. Wesley_s Theory.mp3", "No Role Modelz": "songs/No Role Modelz/No Role Modelz.ogg"}
base = json.load(open("runs/meta.json"))
for name, path in SONGS.items():
    m = logmel(decode(path)).mean(1); lvl = np.convolve(np.pad(m, 25, "edge"), np.ones(50) / 50, "valid")[:len(m)] * 10 / np.log(10)
    quiet = np.median(lvl) - lvl > 15; L = len(m) / 100
    print(f"{name}: {L:.0f} s, near-silent {100 * quiet.mean():.1f}% of it ({100 * quiet[:3000].mean():.0f}% of the first 30 s, {100 * quiet[-3000:].mean():.0f}% of the last 30 s)")
    for way in ("timing network", "hearing", "song"):
        meta = dict(base, **({} if way == "timing network" else {"fill_ends": way}))
        info = generate.make(path, title=name, meta=meta, dev=torch.device("cpu"), out=tempfile.mkdtemp())
        cs = chart_json(next(pathlib.Path(info["folder"]).glob("*.sm")))["charts"]; a, b, q, n = [], [], [0, 0, 0], 0
        for c in cs:
            t = np.array([x[0] for x in c["notes"]]); fr = np.clip(np.round(t * 100).astype(int), 0, len(quiet) - 1)
            a.append(t.min()); b.append(t.max()); n += len(t)
            q[0] += int((quiet[fr] & (t < 30)).sum()); q[1] += int((quiet[fr] & (t > L - 30)).sum()); q[2] += int(quiet[fr].sum())
        print(f"  {way:15s} {len(cs)} levels | first step median {np.median(a):5.1f} s, last {np.median(b):5.1f} s | steps in near-silence: first 30 s {q[0]}, "
              f"last 30 s {q[1]}, anywhere {q[2]} of {n}", flush=True)
