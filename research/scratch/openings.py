"""Do our charts open alike, and which panels do they lean on? python openings.py <split>:<kept folder> [...]"""
import sys, collections, numpy as np
sys.path.insert(0, "src"); sys.path.insert(0, sys.argv[0].rsplit("/", 1)[0])
import pipe_critic as pc
P = pc.load(sys.argv[1:]); slot = np.array([p[0][4] for p in P]); N = "LDUR"
def opening(g, k):
    flat = g.reshape(-1, 4); on = np.isin(flat, (1, 2)); rows = np.flatnonzero(on.any(1))[:k]; return " ".join("".join(N[p] for p in np.flatnonzero(on[r])) for r in rows)
def summary(G):
    use = np.zeros(4); tr = np.zeros((4, 4)); first = np.zeros(4)
    for g in G:
        flat = g.reshape(-1, 4); on = np.isin(flat, (1, 2)); p = on[on.sum(1) == 1].argmax(1)
        if len(p) < 3: continue
        use += np.bincount(p, minlength=4); np.add.at(tr, (p[:-1], p[1:]), 1); first[p[0]] += 1
    return use / use.sum(), tr / tr.sum(), first / first.sum()
print(f"{len(P)} charts ({' '.join(sys.argv[1:])})")
for k in (3, 5):
    ch, co = collections.Counter(opening(p[0][0], k) for p in P), collections.Counter(opening(p[1][0], k) for p in P)
    print(f"  first {k} steps: human {len(ch)} different openings, commonest on {ch.most_common(1)[0][1] / len(P):.0%} | ours {len(co)} different, commonest on {co.most_common(1)[0][1] / len(P):.0%} ({co.most_common(1)[0][0]}), top three cover {sum(v for _, v in co.most_common(3)) / len(P):.0%}")
for nm, m in (("Beginner-Medium", slot <= 2), ("Hard-Challenge", slot >= 3)):
    (uh, th, fh), (uo, to, fo) = summary([p[0][0] for p, k in zip(P, m) if k]), summary([p[1][0] for p, k in zip(P, m) if k])
    print(f"  {nm}: first step on L D U R: human " + " ".join(f"{x:.2f}" for x in fh) + " | ours " + " ".join(f"{x:.2f}" for x in fo) + " || single steps on L D U R: human " + " ".join(f"{x:.3f}" for x in uh) + " | ours " + " ".join(f"{x:.3f}" for x in uo)
          + f" || Left<->Right pairs: human {th[0, 3] + th[3, 0]:.3f}, ours {to[0, 3] + to[3, 0]:.3f} | Down<->Up: human {th[1, 2] + th[2, 1]:.3f}, ours {to[1, 2] + to[2, 1]:.3f} | same panel twice: human {sum(th[a, a] for a in range(4)):.3f}, ours {sum(to[a, a] for a in range(4)):.3f}")
