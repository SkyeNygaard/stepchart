"""Where do jumps sit, in human charts and ours, split by how jumpy the chart is? Kept test run against the human charts
of the same songs and levels. python jump_where.py <folder>"""
import sys, pickle, numpy as np
sys.path.insert(0, "src")
import critic
rows = pickle.load(open("data/bars48/test.pkl", "rb")); H = pickle.load(open(critic.DATA / "test_human.pkl", "rb")); A = pickle.load(open(critic.DATA / "test_arc.pkl", "rb"))
ours = critic.folder_charts(sys.argv[1]); lv = {(sid, m): k for (sid, k), (_, _, _, m, _) in ours.items()}
P = [((H[i], critic.feats4(r["feats"], A[i])), ours[(r["song"], lv[(r["song"], r["meter"])])][:2]) for i, r in enumerate(rows) if (r["song"], r["meter"]) in lv]
def stats(g, f):
    g2 = g.reshape(-1, 4); f2 = np.asarray(f, np.float32).reshape(-1, f.shape[-1]); step = np.isin(g2, (1, 2)); s = np.flatnonzero(step.any(1)); j = step[s].sum(1) >= 2
    if j.sum() < 3: return None
    pos = s % 48; gap_b = np.r_[99, np.diff(s)]; gap_a = np.r_[np.diff(s), 99]
    return dict(share=j.mean(), bar=np.mean(pos[j] == 0), beat=np.mean(pos[j] % 12 == 0), off=np.mean(pos[j] % 12 == 6), fast=np.mean((gap_b[j] <= 3) | (gap_a[j] <= 3)), twice=np.mean(j[1:] & j[:-1]) / max(j.mean(), 1e-9),
                loud=f2[s[j], 1].mean() - f2[s[~j], 1].mean(), start=f2[s[j], 2].mean() - f2[s[~j], 2].mean(), freeze=np.mean((g2[s[j]] == 2).any(1)), same=np.mean([tuple(np.flatnonzero(step[a])) == tuple(np.flatnonzero(step[b])) for a, b in zip(s[j][:-1], s[j][1:])]) if j.sum() > 3 else np.nan,
                lr=np.mean([tuple(np.flatnonzero(step[a])) == (0, 3) for a in s[j]]), ud=np.mean([tuple(np.flatnonzero(step[a])) == (1, 2) for a in s[j]]))
SH, SO = [stats(*a) for a, _ in P], [stats(*b) for _, b in P]
for label, S in (("human", SH), ("ours", SO)):
    S = [x for x in S if x]; sh = np.array([x["share"] for x in S]); cut = np.percentile(np.array([x["share"] for x in SH if x]), [33, 67])
    for nm, m in (("few jumps", sh <= cut[0]), ("middle", (sh > cut[0]) & (sh <= cut[1])), ("many jumps", sh > cut[1])):
        v = lambda k: np.nanmean([x[k] for x, ok in zip(S, m) if ok])
        print(f"  {label:6s} {nm:10s} ({m.sum():3d} charts, jump share {v('share'):.3f}): on a bar start {v('bar'):4.0%} | on a beat {v('beat'):4.0%} | on the half beat {v('off'):4.0%} | a 16th from a neighbour {v('fast'):4.0%} | two jumps in a row (x chance) {v('twice'):.1f} | "
              f"louder rise than other steps {v('loud'):+.2f} | sound start {v('start'):+.2f} | with a freeze {v('freeze'):4.0%} | same two panels as the previous jump {v('same'):4.0%} | left+right {v('lr'):4.0%} | up+down {v('ud'):4.0%}")
