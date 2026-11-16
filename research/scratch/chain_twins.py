"""Does the half-bar rhythm model repeat whole bars less than human charts because its two halves are pointed at
DIFFERENT earlier bars? Each half-bar is told which earlier half-bar it sounds most like (bars.twin_bars) and what was
written there. Variant "bar twins": find the most alike earlier WHOLE bar, and point each half at the same half of it.
Models alone on validation charts' bar lines, chained on their own easier charts as in the generator (critic.write_chain).
  python chain_twins.py <device> [songs=110]"""
import sys, pickle, numpy as np, torch
sys.path.insert(0, "src")
import bars, critic, halfbar
dev = torch.device(sys.argv[1]); nsongs = int(sys.argv[2]) if len(sys.argv) > 2 else 110; models = sys.argv[3:]      # models named: compare them as they are, no twin variants
rows = pickle.load(open("data/bars48/val.pkl", "rb")); ok = lambda r: np.mean(np.asarray(r["pat"]) >= 0) > 0.9 and len(r["pat"]) >= 16
songs = sorted({r["song"] for r in rows}); good = [s for s in songs if all(ok(r) for r in rows if r["song"] == s)]; keep = set(good[1::2][:nsongs])      # chain_eval.py's songs
R = [r for r in rows if r["song"] in keep]; human = [np.asarray(r["pat"]) for r in R]; slot = np.array([r["slot"] for r in R]); hard = slot >= 3
orig = bars.twin_bars


def bar_twins(feats):
    if feats.shape[1] != 24 or len(feats) % 2:
        return orig(feats)
    tb, ab = orig(np.ascontiguousarray(feats).reshape(len(feats) // 2, 48, 3)); t2 = np.repeat(tb, 2)
    return np.where(t2 >= 0, 2 * t2 + np.tile([0, 1], len(tb)), -1), np.repeat(ab, 2)


def sims(feats):
    v = feats.reshape(len(feats), -1).astype(np.float32); v = (v - v.mean(0)) / (v.std(0) + 1e-6); v = v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9); return v @ v.T


def hybrid(feats):                                              # the whole-bar twin where a bar has one, else each half's own
    if feats.shape[1] != 24 or len(feats) % 2:
        return orig(feats)
    (t, a), (tb, ab) = orig(feats), bar_twins(feats); return np.where(tb >= 0, tb, t), np.where(tb >= 0, ab, a)


def follow(feats):                                              # a bar's second half follows its first half's twin, if that sounds alike enough (0.5, as for any twin)
    if feats.shape[1] != 24 or len(feats) % 2:
        return orig(feats)
    sim = sims(feats); twin, alike = (x.copy() for x in orig(feats))
    for u in range(3, len(feats), 2):
        j = twin[u - 1] + 1
        if twin[u - 1] >= 0 and twin[u - 1] % 2 == 0 and j < u - 1 and sim[u, j] >= 0.5:
            twin[u], alike[u] = j, sim[u, j]
    return twin, alike


def stats(pat):
    """Of a chart's bars with 3+ steps: share whose rhythm is that of the bar 1, 2, 4 or 8 back; of the bar just before;
    different rhythms per 100 such bars; and over all bars: same step count as the bar before; share with a twin."""
    p = np.maximum(pat, 0); n = bars.pop(p); big = np.flatnonzero(n >= 3)
    rep = [any(i - k >= 0 and p[i - k] == p[i] for k in (1, 2, 4, 8)) for i in big]; prev = [i >= 1 and p[i - 1] == p[i] for i in big]
    return (np.mean(rep) if len(big) else np.nan, np.mean(prev) if len(big) else np.nan, 100 * len(set(p[big].tolist())) / max(len(big), 1), np.mean(np.diff(n) == 0) if len(n) > 1 else np.nan)


def show(label, G):
    S = np.array([stats(g) for g in G], float)
    agree = np.mean([2 * bars.pop(h[h >= 0] & g[h >= 0]).sum() / max(bars.pop(h[h >= 0]).sum() + bars.pop(g[h >= 0]).sum(), 1) for h, g in zip(human, G)])
    fav = np.array([halfbar.describe48(g, 48)[8] for g in G]); per = np.mean([bars.pop(np.maximum(g, 0)).mean() for g in G])
    print(f"{label:22s} agreement with the human rhythm {agree:.3f} | steps per bar {per:.2f} | repeats the bar 1, 2, 4 or 8 back: {np.nanmean(S[~hard, 0]):.3f} / hard {np.nanmean(S[hard, 0]):.3f}"
          f" | the bar just before: {np.nanmean(S[~hard, 1]):.3f} / {np.nanmean(S[hard, 1]):.3f} | different rhythms per 100 bars: {np.nanmean(S[~hard, 2]):.1f} / {np.nanmean(S[hard, 2]):.1f}"
          f" | same step count as the bar before: {np.nanmean(S[~hard, 3]):.3f} / {np.nanmean(S[hard, 3]):.3f} | favourites {fav[~hard].mean():.1f}% / {fav[hard].mean():.1f}%", flush=True)


print(f"{len(R)} validation charts of {len(keep)} songs ({int(hard.sum())} Hard or Challenge). Each pair of numbers: Beginner-Medium / Hard-Challenge")
tw = [orig(np.ascontiguousarray(r["feats"]).reshape(-1, 24, 3)) for r in R]; bt = [bar_twins(np.ascontiguousarray(r["feats"]).reshape(-1, 24, 3)) for r in R]
print(f"half-bars with a twin: {np.mean([np.mean(t[0] >= 0) for t in tw]):.2f} as now, {np.mean([np.mean(t[0] >= 0) for t in bt]):.2f} with bar twins | "
      f"as now, a bar's two halves point into the same earlier bar: {np.mean([np.mean((t[0][0::2] >= 0) & (t[0][1::2] == t[0][0::2] + 1) & (t[0][0::2] % 2 == 0)) for t in tw]):.2f} of bars")
show("human", human)
if models:
    for name in models: show(name, critic.write_chain(name, R, dev))
    sys.exit()
pairs = lambda fn: np.mean([np.mean((t[0::2] >= 0) & (t[1::2] == t[0::2] + 1) & (t[0::2] % 2 == 0)) for t in (fn(np.ascontiguousarray(r["feats"]).reshape(-1, 24, 3))[0] for r in R)])
print(f"bars whose two halves point into one earlier bar, in order: as now {pairs(orig):.2f}, second half follows the first {pairs(follow):.2f}, whole-bar twin else own {pairs(hybrid):.2f}, whole-bar twins only {pairs(bar_twins):.2f}")
for label, fn, name in (("b5 (as now)", orig, "b5"), ("b5, 2nd half follows", follow, "b5"), ("b5, bar twin else own", hybrid, "b5"), ("b5, bar twins only", bar_twins, "b5")):
    bars.twin_bars = fn; show(label, critic.write_chain(name, R, dev)); bars.twin_bars = orig
