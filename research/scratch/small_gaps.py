"""Three small arrow-side counts on kept whole-pipeline runs, ours against the human chart of the same song and level,
one line per run - to see which survive the spread between runs. python small_gaps.py <folder> [...]"""
import sys, json, collections, numpy as np
sys.path.insert(0, "src"); sys.path.insert(0, sys.argv[0].rsplit("/", 1)[0])
import pipe_critic as pc
def counts(g):
    flat = g.reshape(-1, 4); start = np.isin(flat, (1, 2)); jump = start.sum(1) >= 2; jf = jump & (flat == 2).any(1); L = []
    for r, p in zip(*np.nonzero(flat == 2)):
        e = r + 1
        while e < len(flat) and flat[e, p] == 3: e += 1
        L.append(e - r)
    top = collections.Counter(L).most_common(1)[0][1] / len(L) if len(L) >= 6 else np.nan
    return (jf.sum() / max(jump.sum(), 1) if jump.sum() >= 5 else np.nan, top, len(set(L)) if len(L) >= 6 else np.nan)
for folder in sys.argv[1:]:
    P = pc.load([f"test:{folder}"]); slot = np.array([p[0][4] for p in P]); H = np.array([counts(p[0][0]) for p in P]); O = np.array([counts(p[1][0]) for p in P]); out = []
    for nm, m in (("up to Medium", slot <= 2), ("Hard up", slot >= 3)):
        out.append(f"{nm}: jumps that start a freeze human {np.nanmean(H[m, 0]):.3f} ours {np.nanmean(O[m, 0]):.3f}; commonest freeze length covers human {np.nanmean(H[m, 1]):.2f} ours {np.nanmean(O[m, 1]):.2f}; different lengths human {np.nanmean(H[m, 2]):.1f} ours {np.nanmean(O[m, 2]):.1f}")
    print(folder.split("/")[-1], "|", " || ".join(out), flush=True)
