"""Why does the referee critic (c_dmg: never saw a chart of ours) like the per-song-character charts less? Its score per
chart against the chart's share of jumps and freezes, for the human charts and for two kept runs.
python ref_why.py <critic> <folder> [folder ...]"""
import sys, pickle, numpy as np
sys.path.insert(0, "src")
import critic
name, folders = sys.argv[1], sys.argv[2:]; model, ck = critic.load_model(name, "cpu")
rows = pickle.load(open("data/bars48/test.pkl", "rb")); H = pickle.load(open(critic.DATA / "test_human.pkl", "rb")); A = pickle.load(open(critic.DATA / "test_arc.pkl", "rb"))
def shares(g):
    step = np.isin(g, (1, 2)); n = max(step.any(-1).sum(), 1); return (step.sum(-1) >= 2).sum() / n, (g == 2).any(-1).sum() / n
def report(label, G, sc):
    S = np.array([shares(g) for g in G]); q = np.argsort(S[:, 0]); k = len(q) // 3
    print(f"  {label:10s} mean score {sc.mean():+.2f} | link with jump share {np.corrcoef(S[:, 0], sc)[0, 1]:+.2f}, with freeze share {np.corrcoef(S[:, 1], sc)[0, 1]:+.2f} | "
          f"mean score of the third with fewest jumps {sc[q[:k]].mean():+.2f} (jump share {S[q[:k], 0].mean():.3f}), middle {sc[q[k:2 * k]].mean():+.2f} ({S[q[k:2 * k], 0].mean():.3f}), most {sc[q[2 * k:]].mean():+.2f} ({S[q[2 * k:], 0].mean():.3f})")
for f in folders:
    ours = critic.folder_charts(f); lv = {(sid, m): k for (sid, k), (_, _, _, m, _) in ours.items()}
    pairs = [((H[i], critic.feats4(r["feats"], A[i]), r["b0"], r["meter"], r["slot"]), ours[(r["song"], lv[(r["song"], r["meter"])])]) for i, r in enumerate(rows) if (r["song"], r["meter"]) in lv]
    h, o = critic.score(model, ck, [a for a, _ in pairs], "cpu"), critic.score(model, ck, [b for _, b in pairs], "cpu"); print(f, len(pairs), "charts")
    report("human", [a[0] for a, _ in pairs], h); report("ours", [b[0] for _, b in pairs], o)
