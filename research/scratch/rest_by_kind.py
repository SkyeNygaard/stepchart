"""Do the HUMAN charts of the new music rest longer than the earlier ones? Per kind of music, over the training songs:
charts whose longest stretch without a step (first step to last) is over 6 / 10 s, and rests over 6 s per 10 minutes of
chart (so that longer songs do not look worse only for being longer). CPU only; reads the index.
  python research/scratch/rest_by_kind.py"""
import sys, pickle, numpy as np
sys.path[:0] = ["src", "research/scratch"]
from kinds import kind
G = {}
for s in pickle.load(open("data/index.pkl", "rb")):
    if s["split"] != "train": continue
    k = kind(s); k = ("old, official" if s.get("gold") else "old, fan-made") if k == "old" else k
    for c in s["charts"]:
        if c["is_step"].sum() < 16: continue
        t = np.unique(np.round(c["t"][c["is_step"]], 2)); g = np.diff(t); lv = c.get("level", c["meter"])
        G.setdefault((k, "1-5" if lv <= 5 else "6-9" if lv <= 9 else "10+"), []).append((g.max() > 6, g.max() > 10, (g > 6).sum(), (t[-1] - t[0]) / 60))
print("kind, level band: charts | longest rest over 6 s | over 10 s | rests over 6 s per 10 chart-minutes | typical chart length")
for key in sorted(G):
    a = np.array(G[key], float)
    print(f"  {key[0]:14s} {key[1]:4s} {len(a):6d} | {100 * a[:, 0].mean():5.1f}% | {100 * a[:, 1].mean():5.1f}% | {10 * a[:, 2].sum() / a[:, 3].sum():5.2f} | {np.median(a[:, 3]):4.1f} min")
