"""Does a rhythm model told the step count (b9, spb_in) write that count - and keep the texture? Half-bar models alone
on validation charts' bar lines, chained as in the generator; each chart asked for the HUMAN chart's own count.
  python dens_check.py <device> <model> [model ...]"""
import sys, pickle, numpy as np, torch
sys.path.insert(0, "src")
import bars, critic, halfbar
dev = torch.device(sys.argv[1])
rows = pickle.load(open("data/bars48/val.pkl", "rb")); ok = lambda r: np.mean(np.asarray(r["pat"]) >= 0) > 0.9 and len(r["pat"]) >= 16
songs = sorted({r["song"] for r in rows}); good = [s for s in songs if all(ok(r) for r in rows if r["song"] == s)]; keep = set(good[1::2][:110])
R = [r for r in rows if r["song"] in keep]; human = [np.asarray(r["pat"]) for r in R]; slot = np.array([r["slot"] for r in R]); hard = slot >= 3
def stats(pat):
    p = np.maximum(pat, 0); n = bars.pop(p); big = np.flatnonzero(n >= 3)
    rep = [any(i - k >= 0 and p[i - k] == p[i] for k in (1, 2, 4, 8)) for i in big]
    return (np.mean(rep) if len(big) else np.nan, 100 * len(set(p[big].tolist())) / max(len(big), 1), np.corrcoef(n[:-1], n[1:])[0, 1] if len(n) > 2 and n.std() > 0 else np.nan, n.sum())
def show(label, G):
    S = np.array([stats(g) for g in G], float); H = np.array([stats(h) for h in human], float); fav = np.array([halfbar.describe48(g, 48)[8] for g in G]); ratio = S[:, 3] / np.maximum(H[:, 3], 1)
    agree = np.mean([2 * bars.pop(h[h >= 0] & g[h >= 0]).sum() / max(bars.pop(h[h >= 0]).sum() + bars.pop(g[h >= 0]).sum(), 1) for h, g in zip(human, G)])
    grp = lambda m: f"typical {np.median(ratio[m]):.2f}, within 15%: {np.mean(np.abs(np.log(np.maximum(ratio[m], 1e-3))) < np.log(1.15)):.0%}"
    print(f"{label:8s} steps written per human step - Beginner-Easy {grp(slot <= 1)} | Medium {grp(slot == 2)} | Hard-Challenge {grp(hard)} | all within 15%: {np.mean(np.abs(np.log(np.maximum(ratio, 1e-3))) < np.log(1.15)):.0%}")
    print(f"{'':8s} agreement {agree:.3f} | repeats the bar 1/2/4/8 back {np.nanmean(S[~hard, 0]):.3f} / {np.nanmean(S[hard, 0]):.3f} | different rhythms per 100 bars {np.nanmean(S[~hard, 1]):.1f} / {np.nanmean(S[hard, 1]):.1f} | "
          f"favourites {fav[~hard].mean():.1f}% / {fav[hard].mean():.1f}% | bar-to-bar alike {np.nanmean(S[~hard, 2]):.2f} / {np.nanmean(S[hard, 2]):.2f}", flush=True)
print(f"{len(R)} validation charts ({int(hard.sum())} Hard or Challenge); pairs are up to Medium / Hard-Challenge"); show("human", human)
for name in sys.argv[2:]:
    show(name, critic.write_chain(name, R, dev))
