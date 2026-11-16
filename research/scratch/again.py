"""The cheap version of "a repeat as one choice": while drawing, a little extra (added to the score) for the rhythm this
half of the bar had 1, 2, 4 or 8 bars back. Half-bar model b5 alone on validation charts, chained as in the generator.
How large must the extra be for bars to repeat as often as in human charts - and what else moves?
  python again.py <device> <extra> [extra ...]"""
import sys, pickle, numpy as np, torch
sys.path.insert(0, "src"); sys.path.insert(0, sys.argv[0].rsplit("/", 1)[0])
import bars, critic, halfbar
dev = torch.device(sys.argv[1]); extras = [float(x) for x in sys.argv[2:]]
rows = pickle.load(open("data/bars48/val.pkl", "rb")); ok = lambda r: np.mean(np.asarray(r["pat"]) >= 0) > 0.9 and len(r["pat"]) >= 16
songs = sorted({r["song"] for r in rows}); good = [s for s in songs if all(ok(r) for r in rows if r["song"] == s)]; keep = set(good[1::2][:110])
R = [r for r in rows if r["song"] in keep]; human = [np.asarray(r["pat"]) for r in R]; hard = np.array([r["slot"] for r in R]) >= 3
def stats(pat):
    p = np.maximum(pat, 0); n = bars.pop(p); big = np.flatnonzero(n >= 3)
    rep = [any(i - k >= 0 and p[i - k] == p[i] for k in (1, 2, 4, 8)) for i in big]; prev = [i >= 1 and p[i - 1] == p[i] for i in big]
    return (np.mean(rep) if len(big) else np.nan, np.mean(prev) if len(big) else np.nan, 100 * len(set(p[big].tolist())) / max(len(big), 1), np.mean(np.diff(n) == 0) if len(n) > 1 else np.nan, n.mean(), np.corrcoef(n[:-1], n[1:])[0, 1] if len(n) > 5 and n.std() > 0 else np.nan)
def show(label, G):
    S = np.array([stats(g) for g in G], float); fav = np.array([halfbar.describe48(g, 48)[8] for g in G])
    agree = np.mean([2 * bars.pop(h[h >= 0] & g[h >= 0]).sum() / max(bars.pop(h[h >= 0]).sum() + bars.pop(g[h >= 0]).sum(), 1) for h, g in zip(human, G)])
    print(f"{label:12s} agreement {agree:.3f} | steps a bar {np.nanmean(S[:, 4]):.2f} | repeats the bar 1/2/4/8 back {np.nanmean(S[~hard, 0]):.3f} / {np.nanmean(S[hard, 0]):.3f} | the bar before {np.nanmean(S[~hard, 1]):.3f} / {np.nanmean(S[hard, 1]):.3f}"
          f" | different rhythms per 100 bars {np.nanmean(S[~hard, 2]):.1f} / {np.nanmean(S[hard, 2]):.1f} | same count as the bar before {np.nanmean(S[~hard, 3]):.3f} / {np.nanmean(S[hard, 3]):.3f} | favourites {fav[~hard].mean():.1f}% / {fav[hard].mean():.1f}% | bar-to-bar alike {np.nanmean(S[~hard, 5]):.2f} / {np.nanmean(S[hard, 5]):.2f}", flush=True)
print(f"{len(R)} validation charts ({int(hard.sum())} Hard or Challenge); pairs are Beginner-Medium / Hard-Challenge"); show("human", human)
orig = bars.write_rhythms
for x in extras:
    bars.write_rhythms = lambda model, ck, charts, d, **kw: orig(model, ck, [dict(c, again=x, again_back=(2, 4, 8, 16)) for c in charts] if x else charts, d, **kw)
    show(f"extra {x:g}", critic.write_chain("b5", R, dev)); bars.write_rhythms = orig
