"""The same for our library charts (bar version): freezes and jumps in intense vs mellow sections. CPU."""
import sys, pathlib, numpy as np
sys.path.insert(0, "src")
from preview import chart_json
from prep import decode, logmel
from generate import intensity
import flow
out = {}
for d in sorted(pathlib.Path("songs").iterdir()):
    if "(" in d.name or not (d / "info.json").exists(): continue
    sm = next(d.glob("*.sm"), None); og = next(d.glob("*.ogg"), None)
    if sm is None or og is None: continue
    arc = intensity(logmel(decode(og))); T = len(arc); cj = chart_json(sm)
    for c in cj["charts"]:
        ts, beat, state = flow.from_notes(cj, c)
        if len(ts) < 60: continue
        I = arc[np.clip(np.round(ts * 100).astype(int), 0, T - 1)]; jump = (state > 0).sum(1) >= 2; hold = (state == 2).any(1); sec = (beat // 16).astype(int)
        R = np.array([(I[sec == k].mean(), jump[sec == k].mean(), hold[sec == k].mean(), (sec == k).sum()) for k in np.unique(sec) if (sec == k).sum() >= 4])
        if len(R) < 8: continue
        hi, lo = R[:, 0] > 0.5, R[:, 0] < -0.5; g = 0 if c["meter"] <= 5 else 1 if c["meter"] <= 9 else 2
        out.setdefault(g, []).append((np.corrcoef(R[:, 0], R[:, 3])[0, 1], R[hi, 1].mean() if hi.any() else np.nan, R[lo, 1].mean() if lo.any() else np.nan, R[hi, 2].mean() if hi.any() else np.nan, R[lo, 2].mean() if lo.any() else np.nan))
for g, name in enumerate(["levels 1-5", "levels 6-9", "levels 10+"]):
    A = np.array(out[g]); m = np.nanmean(A, 0); print(f"  ours, {name:10s} {len(A):4d} charts | steps follow intensity {m[0]:+.2f} | jumps in intense vs mellow sections {m[1]:5.1%} vs {m[2]:5.1%} | freezes {m[3]:5.1%} vs {m[4]:5.1%}")
