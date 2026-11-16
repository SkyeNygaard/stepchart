"""What does the fingerprint critic (c_gen: human against our b5 + a4 charts) key on? Validation charts.
(1) Is it "every chart of ours has the average share of jumps and freezes"? - its score against how far a chart's shares
    are from its difficulty's average, for human charts and for ours.
(2) Which part of the picture carries it? - the same human and our charts rescored with one thing removed from both:
    freezes turned into taps, jumps cut to one panel, the arrows scrambled (rhythm kept), the audio silenced.
python keyed.py [critic=c_gen]"""
import sys, pickle, numpy as np
sys.path.insert(0, "src")
import critic
from sklearn.metrics import roc_auc_score
name = sys.argv[1] if len(sys.argv) > 1 else "c_gen"; m, ck = critic.load_model(name, "cpu"); ds = critic.Stretches("val", {"other": 1}, True); rng = np.random.default_rng(0)
idx = ds.have[rng.permutation(len(ds.have))[:400]]; R = [ds.rows[i] for i in idx]
H = [ds.human[i] for i in idx]; O = [ds.fake[int(i)]["b5"] for i in idx]; F = [critic.feats4(r["feats"], ds.arc[i]) for r, i in zip(R, idx)]
sc = lambda G, FF=F: critic.score(m, ck, [(g, f, r["b0"], r["meter"], r["slot"]) for g, f, r in zip(G, FF, R)], "cpu")
sh, so = sc(H), sc(O); auc = lambda a, b: roc_auc_score(np.r_[np.ones(len(a)), np.zeros(len(b))], np.r_[a, b]); slot = np.array([r["slot"] for r in R])
print(f"critic {name}, {len(R)} validation charts: ranks the human chart above ours {auc(sh, so):.3f}")
share = lambda g: (float((np.isin(g, (1, 2)).sum(-1) >= 2).sum() / max(np.isin(g, (1, 2)).any(-1).sum(), 1)), float((g == 2).any(-1).sum() / max(np.isin(g, (1, 2)).any(-1).sum(), 1)))
SH, SO = np.array([share(g) for g in H]), np.array([share(g) for g in O])
print("  share of steps that are jumps / start a freeze, by difficulty (Beginner..Challenge): mean and spread (std)")
for k in range(5):
    q = slot == k
    print(f"    {k}: human jumps {SH[q, 0].mean():.3f} +- {SH[q, 0].std():.3f}, ours {SO[q, 0].mean():.3f} +- {SO[q, 0].std():.3f} | human freezes {SH[q, 1].mean():.3f} +- {SH[q, 1].std():.3f}, ours {SO[q, 1].mean():.3f} +- {SO[q, 1].std():.3f}")
dev = lambda S: np.array([np.abs((S[j] - SH[slot == slot[j]].mean(0)) / (SH[slot == slot[j]].std(0) + 1e-6)).mean() for j in range(len(S))])
print(f"  (1) link between the critic's score and how unusual a chart's jump and freeze shares are for its difficulty: human charts {np.corrcoef(dev(SH), sh)[0, 1]:+.2f}, ours {np.corrcoef(dev(SO), so)[0, 1]:+.2f}")
print(f"      human charts with ordinary shares (nearest half to the average): ranked above ours {auc(sh[dev(SH) <= np.median(dev(SH))], so):.3f}; with unusual shares: {auc(sh[dev(SH) > np.median(dev(SH))], so):.3f}")
def taps(g): g = g.copy(); g[g == 2] = 1; g[g == 3] = 0; return g
def single(g):
    g = g.copy(); flat = g.reshape(-1, 4)
    for r in np.flatnonzero(np.isin(flat, (1, 2)).sum(1) >= 2):
        keep = np.flatnonzero(np.isin(flat[r], (1, 2)))[0]; v = flat[r, keep]; flat[r][np.isin(flat[r], (1, 2))] = 0; flat[r, keep] = v
    return g
quiet = [np.concatenate([f[..., :1], np.zeros_like(f[..., 1:])], -1) for f in F]
print("  (2) the same charts with one thing removed from both sides:")
for label, fn, FF in (("freezes turned into taps", taps, F), ("jumps cut to one panel", single, F), ("freezes into taps and jumps cut", lambda g: single(taps(g)), F), ("arrows scrambled, rhythm kept", lambda g: critic.damage("arrows", g, rng), F), ("audio silenced", lambda g: g, quiet)):
    print(f"      {label:34s} human ranked above ours {auc(sc([fn(g) for g in H], FF), sc([fn(g) for g in O], FF)):.3f}")
# (3) where the freezes start, or how long they last?
def nolen(g): g = g.copy(); g[g == 3] = 0; return g                       # starts kept, lengths hidden
def fixed(g, n=6):                                                         # every freeze half a beat long
    g = nolen(g); flat = g.reshape(-1, 4)
    for r, p in zip(*np.nonzero(flat == 2)):
        seg = flat[r + 1:r + n, p]; seg[seg == 0] = 3
    return g
def lens(G):                                                               # freeze lengths in positions (48 a bar), and what follows the end
    L, gap, more = [], [], []
    for g in G:
        flat = g.reshape(-1, 4); step = np.isin(flat, (1, 2)).any(1); nxt = np.flatnonzero(step)
        for r, p in zip(*np.nonzero(flat == 2)):
            e = r + 1
            while e < len(flat) and flat[e, p] == 3: e += 1
            L.append(e - r); k = nxt[np.searchsorted(nxt, r + 1):][:1]; gap.append((e - k[0]) if len(k) else 0); more.append(int(step[r + 1:e].sum()))
    return np.array(L), np.array(gap), np.array(more)
print("  (3) freezes: where they start, or how long they last?")
for label, fn in (("lengths hidden (starts kept)", nolen), ("every freeze half a beat long", fixed)):
    print(f"      {label:34s} human ranked above ours {auc(sc([fn(g) for g in H]), sc([fn(g) for g in O])):.3f}")
(Lh, gh, mh), (Lo, go, mo) = lens(H), lens(O)
q = lambda x: " ".join(f"{v:.0f}" for v in np.percentile(x, [10, 25, 50, 75, 90]))
print(f"      freeze length in 48ths of a bar (10th, 25th, 50th, 75th, 90th percentile): human {q(Lh)} | ours {q(Lo)}")
print(f"      a freeze ends exactly on the next step: human {np.mean(gh == 0):.1%}, ours {np.mean(go == 0):.1%} | ends before it: human {np.mean(gh < 0):.1%}, ours {np.mean(go < 0):.1%} | runs past it: human {np.mean(gh > 0):.1%}, ours {np.mean(go > 0):.1%}")
for v, nm in ((12, "exactly one beat"), (6, "exactly half a beat"), (24, "exactly two beats"), (3, "a sixteenth")):
    print(f"      freezes of {nm}: human {np.mean(Lh == v):.1%}, ours {np.mean(Lo == v):.1%}", end=" |")
print(f"\n      lengths that are not a whole number of sixteenths: human {np.mean(Lh % 3 != 0):.1%}, ours {np.mean(Lo % 3 != 0):.1%}")
