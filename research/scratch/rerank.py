"""Does the critic make the rhythm more human by yardsticks it never saw?   (half-bar model b5 alone, validation bar lines)
  python rerank.py drafts [K=8] [dev=mps] [max charts=420]   K drafts of every chart (K whole chains, different draws) -> data/critic/val_drafts.pkl   GPU
  python rerank.py judge <critic> [referee critics ...]       keep draft 0 (as now) / the critic's favourite / its least liked (a control: must be worse)
  python rerank.py smc <critic> [K=8] [dev] [every=4 bars] [beta=2]    the same K drafts again, every chart shown draft 0 of its easier level, once
                                                              left alone and once compared every few bars, the weak dropped and the strong copied (critic.referee) -> val_smc_<critic>.pkl   GPU
  python rerank.py judge2 <critic> [referee critics ...]      ... and how those come out
Yardsticks the critic never saw: the hand-measure rhythm judge (bars.describe, boosted trees, folds by song; 0.5 = cannot
tell from human), agreement with the human rhythm, steps on audible positions, and referee critics trained apart."""
import sys, pickle, numpy as np
sys.path.insert(0, "src")
import bars, critic, halfbar
F = critic.DATA / "val_drafts.pkl"; rows = pickle.load(open("data/bars48/val.pkl", "rb"))
def setup():
    d = pickle.load(open(F, "rb")); R = [rows[i] for i in d["idx"]]; A = pickle.load(open(critic.DATA / "val_arc.pkl", "rb"))
    return d, R, [critic.feats4(r["feats"], A[i]) for r, i in zip(R, d["idx"])]
grid = lambda pat: np.concatenate([((np.maximum(pat, 0)[:, None] >> np.arange(48)) & 1).astype(np.uint8)[..., None], np.zeros((len(pat), 48, 3), np.uint8)], -1)
def scorer(name, R, F4):
    m, ck = critic.load_model(name, "cpu"); assert not ck["arrows"], "a rhythm-only critic is needed here (train --rhythm)"
    return lambda P_: critic.score(m, ck, [(grid(p), f, r["b0"], r["meter"], r["slot"]) for p, f, r in zip(P_, F4, R)], "cpu")
def report(R, F4, sets, refs):
    """sets: {name: one rhythm per chart}; refs: {critic name: scorer}."""
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import GroupKFold
    n = len(R); human = [np.asarray(r["pat"]) for r in R]; slot = np.array([r["slot"] for r in R]); song = np.array([r["song"] for r in R]); Dh = np.array([halfbar.describe48(h, 48) for h in human])
    six = sum(1 << (3 * k) for k in range(16)); tr = lambda P_: 100 * sum(bars.pop(np.maximum(p, 0) & ~six).sum() for p in P_) / max(sum(bars.pop(np.maximum(p, 0)).sum() for p in P_), 1)
    heard = lambda P_: np.mean([(((np.maximum(g, 0)[:, None] >> np.arange(48)) & 1).astype(bool) & (r["feats"][..., 2] > 0.5)).sum() / max(bars.pop(np.maximum(g, 0)).sum(), 1) for g, r in zip(P_, R)])
    rh = {k: f(human) for k, f in refs.items()}
    print("  kept                         | hand-measure judge | agreement with human | steps on an audible position | favourites %, hard | different rhythms per 100 bars | steps per bar | triplet or swung steps %" + "".join(f" | {k} ranks the human above it" for k in refs))
    for name, G in sets.items():
        Dg = np.array([halfbar.describe48(g, 48) for g in G]); X = np.concatenate([np.column_stack([Dh, slot]), np.column_stack([Dg, slot])]); y = np.r_[np.zeros(n), np.ones(n)]; p = np.zeros(2 * n)
        for a, b in GroupKFold(5).split(X, y, np.r_[song, song]):
            p[b] = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06, max_leaf_nodes=8, l2_regularization=1.0, random_state=0).fit(X[a], y[a]).predict_proba(X[b])[:, 1]
        agree = np.mean([2 * bars.pop(h[h >= 0] & g[h >= 0]).sum() / max(bars.pop(h[h >= 0]).sum() + bars.pop(g[h >= 0]).sum(), 1) for h, g in zip(human, G)])
        print(f"  {name:28s} | {roc_auc_score(y, p):.3f} | {agree:.3f} | {heard(G):.3f} | {Dg[:, 8].mean():.1f}, {Dg[slot >= 3, 8].mean():.1f} | {Dg[:, 1].mean():.1f} | {Dg[:, 5].mean():.2f} | {tr(G):.2f}"
              + "".join(f" | {np.mean(rh[k][:, None] > f(G)[None]):.3f}" for k, f in refs.items()), flush=True)
    print(f"  human charts                 |   -   |   -   | {heard(human):.3f} | {Dh[:, 8].mean():.1f}, {Dh[slot >= 3, 8].mean():.1f} | {Dh[:, 1].mean():.1f} | {Dh[:, 5].mean():.2f} | {tr(human):.2f}")
cmd = sys.argv[1]
if cmd == "drafts":
    import torch
    K = int(sys.argv[2]) if len(sys.argv) > 2 else 8; dev = torch.device(sys.argv[3] if len(sys.argv) > 3 else "mps"); cap = int(sys.argv[4]) if len(sys.argv) > 4 else 420
    ok = lambda r: np.mean(np.asarray(r["pat"]) >= 0) > 0.9 and len(r["pat"]) >= 16; songs = sorted({r["song"] for r in rows}); good = [s for s in songs if all(ok(r) for r in rows if r["song"] == s)]; keep, n = set(), 0
    for s in good[::2]:
        if n < cap: keep.add(s); n += sum(r["song"] == s for r in rows)
    idx = [i for i, r in enumerate(rows) if r["song"] in keep]
    pickle.dump({"idx": idx, "drafts": [critic.write_chain("b5", [rows[i] for i in idx], dev, seed=k) for k in range(K)]}, open(F, "wb")); print(len(idx), "charts,", K, "drafts each")
elif cmd == "judge":
    d, R, F4 = setup(); D = d["drafts"]; K, n = len(D), len(R); sc = scorer(sys.argv[2], R, F4); S = np.stack([sc(D[k]) for k in range(K)], 1); Sh = sc([r["pat"] for r in R])
    print(f"{n} validation charts, {K} drafts each from the half-bar model alone; critic {sys.argv[2]}: human charts score {Sh.mean():+.2f}, a draft {S.mean():+.2f}; it ranks the human above a draft {np.mean(Sh[:, None] > S):.3f} of the time")
    sets = {"draft 0 (as now)": np.zeros(n, int), "critic's favourite of 8": S.argmax(1), "critic's least liked of 8": S.argmin(1), "a random draft": np.random.default_rng(0).integers(0, K, n), "favourite of the first 4": S[:, :4].argmax(1)}
    report(R, F4, {k: [D[q][j] for j, q in enumerate(v)] for k, v in sets.items()}, {nm: scorer(nm, R, F4) for nm in sys.argv[3:]})
elif cmd == "smc":
    import torch
    name = sys.argv[2]; K = int(sys.argv[3]) if len(sys.argv) > 3 else 8; dev = torch.device(sys.argv[4] if len(sys.argv) > 4 else "mps"); every = int(sys.argv[5]) if len(sys.argv) > 5 else 4; beta = float(sys.argv[6]) if len(sys.argv) > 6 else 2.0
    d, R, F4 = setup(); n = len(R); model, ck, RU, chart = critic.alone("b5", R, dev); cm, cck = critic.load_model(name, "cpu"); rng = np.random.default_rng(0)
    songs = {};  [songs.setdefault(r["song"], []).append(j) for j, r in enumerate(R)]; code = {s: int(rng.choice(bars.NSTYLE, p=ck["styles"]["share"])) + 1 for s in songs}
    prev = {}
    for s, js in songs.items():
        js = sorted(js, key=lambda j: R[j]["meter"])
        for a, b in zip([None] + js[:-1], js): prev[b] = a
    out = {"plain": [None] * n, "smc": [None] * n}
    for arm in out:
        for k0 in range(0, n, 24):
            js = list(range(k0, min(k0 + 24, n))); charts, items, groups = [], [], []
            for j in js:
                for k in range(K):
                    charts.append(chart(j, code[R[j]["song"]], None if prev[j] is None else (prev[j], halfbar.halves(d["drafts"][0][prev[j]])), seed=k))
                    items.append((F4[j], R[j]["b0"], R[j]["meter"], R[j]["slot"])); groups.append(j)
            rs = (2 * every, critic.referee(cm, cck, ck["vocab"], items, groups, unit=2, beta=beta)) if arm == "smc" else None
            pats = bars.write_rhythms(model, ck, charts, dev, resample=rs)
            for q, j in enumerate(js): out[arm][j] = [halfbar.whole(p) for p in pats[q * K:(q + 1) * K]]
            print(arm, min(k0 + 24, n), "of", n, flush=True)
    pickle.dump(out, open(critic.DATA / f"val_smc_{name}.pkl", "wb"))
elif cmd == "judge2":
    d, R, F4 = setup(); n = len(R); out = pickle.load(open(critic.DATA / f"val_smc_{sys.argv[2]}.pkl", "rb")); sc = scorer(sys.argv[2], R, F4); K = len(out["plain"][0])
    S = {arm: np.stack([sc([out[arm][j][k] for j in range(n)]) for k in range(K)], 1) for arm in out}
    same = np.mean([len({p.tobytes() for p in out["smc"][j]}) for j in range(n)])
    print(f"{n} validation charts, {K} drafts each, every chart shown draft 0 of its easier level; critic {sys.argv[2]}. Left alone a draft scores {S['plain'].mean():+.2f}; compared every few bars {S['smc'].mean():+.2f} ({same:.1f} of {K} final drafts still differ)")
    sets = {"left alone: draft 0": [out["plain"][j][0] for j in range(n)], "left alone: favourite of 8": [out["plain"][j][k] for j, k in enumerate(S["plain"].argmax(1))],
            "compared: favourite of 8": [out["smc"][j][k] for j, k in enumerate(S["smc"].argmax(1))], "compared: a random survivor": [out["smc"][j][k] for j, k in enumerate(np.random.default_rng(0).integers(0, K, n))],
            "left alone: least liked": [out["plain"][j][k] for j, k in enumerate(S["plain"].argmin(1))]}
    report(R, F4, sets, {nm: scorer(nm, R, F4) for nm in sys.argv[3:]})
