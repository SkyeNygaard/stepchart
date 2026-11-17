"""Is the rhythm network taught on timing opinions that are surer than the ones it meets on a new song? Its training rows
hold the timing network's reading of each grid position for songs the timing network was itself trained on; its validation
rows, for songs the timing network never saw. For both (data/bars48x, 48 positions a bar, as b5-b11s were taught):
  - of the human's steps, how many sit on a position the timing network reads at 0.5+, 0.25-0.5, under 0.25;
  - how often a position read at a given value carries a human step;
  - bars with no position at 0.5+ but two or more at 0.25+ ("half-sure bars", what Wesley's Theory 3:00-3:30 is made of):
    how common, and how many steps the human puts in one.
  python research/scratch/stack_check.py [folder=data/bars48x]"""
import sys, pickle, numpy as np
D = sys.argv[1] if len(sys.argv) > 1 else "data/bars48x"; EDG = [0, 0.05, 0.15, 0.25, 0.35, 0.5, 0.75, 1.01]
for split in ("train", "val"):
    R = [r for r in pickle.load(open(f"{D}/{split}.pkl", "rb")) if not r.get("dd")]; H = np.zeros((2, len(EDG) - 1)); bars_n = half = half_steps = half_mass = full_steps = full_n = 0
    for r in R:
        pat = np.asarray(r["pat"], np.int64); ok = pat >= 0
        if not ok.any(): continue
        p = 1 / (1 + np.exp(-np.asarray(r["feats"], np.float32)[ok][..., 0])); st = ((pat[ok][:, None] >> np.arange(48)) & 1).astype(bool)
        b = np.digitize(p, EDG) - 1
        for k in (0, 1): H[k] += np.bincount(b[st == bool(k)], minlength=len(EDG) - 1)[:len(EDG) - 1]
        hs = (p.max(1) < 0.5) & ((p >= 0.25).sum(1) >= 2); bars_n += len(p); half += int(hs.sum()); half_steps += int(st[hs].sum()); half_mass += float((p[hs] >= 0.25).sum())
        fs = p.max(1) >= 0.5; full_n += int(fs.sum()); full_steps += int(st[fs].sum())
    s = H[1]; print(f"{split}: {len(R)} charts, {int(bars_n)} bars, {int(s.sum())} human steps on the grid")
    print(f"  human steps on a position read at 0.5+: {100 * s[5:].sum() / s.sum():.1f}% | 0.25-0.5: {100 * s[3:5].sum() / s.sum():.1f}% | under 0.25: {100 * s[:3].sum() / s.sum():.1f}%")
    print("  a position read at ... carries a human step: " + " | ".join(f"{EDG[i]:.2f}-{min(EDG[i + 1], 1):.2f}: {100 * H[1, i] / max(H[:, i].sum(), 1):.0f}%" for i in range(1, len(EDG) - 1)))
    print(f"  half-sure bars: {100 * half / bars_n:.1f}% of bars; the human puts {half_steps / max(half, 1):.2f} steps in one ({half_steps / max(half_mass, 1):.2f} per position at 0.25+); bars with a position at 0.5+: {full_steps / max(full_n, 1):.2f} steps", flush=True)
