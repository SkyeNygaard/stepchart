"""Do human charts change the kind of step with the song's intensity? Validation charts, sections of 4 bars: share of
jumps and of freezes among a section's steps against how loud the mix is there (2 s smoothing, song-wise z). CPU."""
import sys, pickle, numpy as np
sys.path.insert(0, "src")
from arrows import chart_arrays
from generate import intensity
S_ = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == "val" and s["style"] == "ddr_ac"]
out = {}
for s in S_:
    mel = np.load(f"data/feat/{s['id']}.npy", mmap_mode="r"); arc = intensity(np.asarray(mel, np.float32)); T = len(arc)
    for c in s["charts"]:
        if c["slot"] > 4 or c["is_step"].sum() < 60: continue
        a = chart_arrays(c); fr = np.clip(np.round(a["t"] * 100).astype(int) + s["lag"], 0, T - 1); I = arc[fr]
        jump = (a["state"] > 0).sum(1) >= 2; hold = (a["state"] == 2).any(1); sec = (a["beat"] // 16).astype(int)
        rows = [(I[sec == k].mean(), jump[sec == k].mean(), hold[sec == k].mean(), (sec == k).sum()) for k in np.unique(sec) if (sec == k).sum() >= 4]
        if len(rows) < 8: continue
        R = np.array(rows); cc = lambda x: np.corrcoef(R[:, 0], x)[0, 1] if x.std() > 0 else np.nan
        hi, lo = R[:, 0] > 0.5, R[:, 0] < -0.5
        out.setdefault(c["slot"], []).append((cc(R[:, 1]), cc(R[:, 2]), cc(R[:, 3]), R[hi, 1].mean() if hi.any() else np.nan, R[lo, 1].mean() if lo.any() else np.nan,
                                              R[hi, 2].mean() if hi.any() else np.nan, R[lo, 2].mean() if lo.any() else np.nan))
print("per difficulty, averages over charts: link (-1..1) between a section's intensity and its share of jumps, share of freezes, number of steps | jumps in intense vs mellow sections | freezes in intense vs mellow sections")
for sl, name in enumerate(["Beginner", "Easy", "Medium", "Hard", "Challenge"]):
    if sl in out:
        A = np.array(out[sl]); m = np.nanmean(A, 0)
        print(f"  {name:10s} {len(A):4d} charts | {m[0]:+.2f}  {m[1]:+.2f}  {m[2]:+.2f} | {m[3]:5.1%} vs {m[4]:5.1%} | {m[5]:5.1%} vs {m[6]:5.1%}")
