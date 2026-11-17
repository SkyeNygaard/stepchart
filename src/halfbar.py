"""Rhythm in half bars (model b5, the one in use): two choices per bar from a stock of 719 half-bar rhythms instead of one
from 6,049 whole-bar ones. The half-bar stock covers 99.8% of the bars human charts write and 92.8% of their triplet /
swung bars (whole bars: 96.6% and 47.4%). Same network and training as b3 (src/bars.py); README, Results 16.
  python src/halfbar.py prep            data/bars48/*.pkl -> data/bars24h/*.pkl (every bar cut in two; after bars.py prep)   CPU
  python src/halfbar.py train [steps]   -> runs/b5 (shown the next easier chart, like b3; 6,000 rounds, 13 min, best near 3,000)   GPU
  python src/halfbar.py eval            validation charts, model alone building on its own easier charts, against b3 and human
  python src/halfbar.py check           self-check
src/generate.py: bar_rhythms writes two choices per bar when the stock it is given has 24 positions."""
import sys, pickle, argparse, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import bars
LO = (1 << 24) - 1
def halves(pat):
    p = np.asarray(pat, np.int64); out = np.empty(2 * len(p), np.int64); out[0::2] = np.where(p < 0, -1, p & LO); out[1::2] = np.where(p < 0, -1, p >> 24); return out
def whole(h):
    h = np.asarray(h, np.int64); a, b = h[0::2], h[1::2]; return np.where((a < 0) | (b < 0), -1, a | (b << 24))
describe48 = bars.describe
bars.describe = lambda pat, P=16: describe48(whole(pat), 48) if P == 24 else describe48(pat, P)      # a chart's style is judged on whole bars
bars.view = lambda r, P: r
if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "check":
        p = np.array([0, 1, (1 << 47) | 5, -1, (1 << 24) | (1 << 23)], np.int64); h = halves(p)
        assert (whole(h) == p).all() and h.tolist() == [0, 0, 1, 0, 5, 1 << 23, -1, -1, 1 << 23, 1]
        print("halfbar.py self-check passed")
    elif cmd == "prep":                                         # prep [from, default data/bars48] [to, default data/bars24h]
        src, dst = (sys.argv[2:4] + ["data/bars48", "data/bars24h"][len(sys.argv[2:4]):])[:2]; pathlib.Path(dst).mkdir(exist_ok=True)
        for split in ("val", "train"):
            rows = pickle.load(open(f"{src}/{split}.pkl", "rb"))
            out = [dict(song=r["song"], slot=r["slot"], meter=r["meter"], pack=r["pack"], style=r["style"], gold=r["gold"], q=r["q"], b0=2 * r["b0"], dd=r.get("dd", False),
                        feats=np.ascontiguousarray(r["feats"]).reshape(-1, 24, r["feats"].shape[-1]), pat=halves(r["pat"])) for r in rows]
            assert all((whole(o["pat"]) == np.asarray(r["pat"])).all() for o, r in zip(out[:200], rows[:200]))
            pickle.dump(out, open(f"{dst}/{split}.pkl", "wb")); print(split, len(out), "charts", flush=True)
    elif cmd == "train":                                        # train [steps] [name, default b5] [data, default data/bars24h] [no-dd]
        steps, name, data = (sys.argv[2:5] + ["6000", "b5", "data/bars24h"][len(sys.argv[2:5]):])[:3]
        bars.DATA = data; bars.CTX = 128
        bars.train(argparse.Namespace(name=name, grid=24, styles_from="b1", link=True, steps=int(steps), batch=64, lr=5e-4, device="mps", train_on="train",
                                      no_dd="no-dd" in sys.argv, channels=3 if "c3" in sys.argv else None))   # no-dd: leave out the drums-down charts
                                                                                                              # (bars.prep dd_splits); c3: hide the level input
    else:
        import torch
        from sklearn.ensemble import HistGradientBoostingClassifier
        from sklearn.metrics import roc_auc_score
        from sklearn.model_selection import GroupKFold
        dev = torch.device("mps"); six = sum(1 << (3 * k) for k in range(16)); odd = sum(1 << (3 * k) for k in range(1, 16, 2))
        def setup(name, data, P):
            bars.CTX = 128 if P == 24 else 64
            model, ck = bars.load_model(name, dev); rows = [r for r in pickle.load(open(f"{data}/val.pkl", "rb"))]; bars.link(rows, P); return model, ck, rows
        def chain(model, ck, rows, P, keep_songs):
            songs = {}
            for r in rows: songs.setdefault(r["song"], []).append(r)
            rng = np.random.default_rng(0); out = {}; todo = {s: sorted(songs[s], key=lambda r: r["meter"]) for s in keep_songs}
            for s in keep_songs:
                code = int(rng.choice(bars.NSTYLE, p=ck["styles"]["share"])) + 1
                for r in songs[s]: r["code"] = code
            for depth in range(5):
                batch = [(s, todo[s][depth]) for s in keep_songs if len(todo[s]) > depth]
                if not batch: break
                charts = []
                for s, r in batch:
                    prev = todo[s][depth - 1] if depth else None
                    charts.append(dict(r, guide=1.5, below=np.zeros_like(r["below"]) if prev is None else bars.below_feats(out[id(prev)], prev["b0"], prev["meter"], len(r["pat"]), r["b0"], P)))
                for (s, r), g in zip(batch, bars.write_rhythms(model, ck, charts, dev, seed=1)): out[id(r)] = g
            return [(r, out[id(r)]) for s in keep_songs for r in todo[s]]
        m3, ck3, rows3 = setup("b3", "data/bars48", 48); ok = lambda r: np.mean(np.asarray(r["pat"]) >= 0) > 0.9 and len(r["pat"]) >= 16
        songs = sorted({r["song"] for r in rows3}); good = {s for s in songs if all(ok(r) for r in rows3 if r["song"] == s)}; keep = sorted(good)[::2][:110]
        res3 = chain(m3, ck3, [r for r in rows3 if r["song"] in keep], 48, keep); human = [np.asarray(r["pat"]) for r, _ in res3]; slot = np.array([r["slot"] for r, _ in res3]); group = np.array([r["song"] for r, _ in res3])
        Dh = np.array([describe48(h, 48) for h in human]); hard = slot >= 3
        def judge(Dg):
            X = np.concatenate([np.column_stack([Dh, slot]), np.column_stack([Dg, slot])]); y = np.r_[np.zeros(len(Dh)), np.ones(len(Dg))]; g2 = np.r_[group, group]; p = np.zeros(len(y))
            for a, b in GroupKFold(5).split(X, y, g2):
                p[b] = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06, max_leaf_nodes=8, l2_regularization=1.0, random_state=0).fit(X[a], y[a]).predict_proba(X[b])[:, 1]
            return roc_auc_score(y, p)
        def show(label, G):
            D = np.array([describe48(g, 48) for g in G]); agree = np.mean([2 * bars.pop(h[h >= 0] & g[h >= 0]).sum() / max(bars.pop(h[h >= 0]).sum() + bars.pop(g[h >= 0]).sum(), 1) for h, g in zip(human, G)])
            tr = lambda P_, m: 100 * sum(bars.pop(np.maximum(p, 0) & ~six).sum() for p, k in zip(P_, m) if k) / max(sum(bars.pop(np.maximum(p, 0)).sum() for p, k in zip(P_, m) if k), 1)
            s16 = lambda P_: 100 * sum(bars.pop(np.maximum(p, 0) & odd).sum() for p, k in zip(P_, hard) if k) / max(sum(bars.pop(np.maximum(p, 0)).sum() for p, k in zip(P_, hard) if k), 1)
            print(f"  {label:26s} judge {judge(D):.3f} | agree {agree:.3f} | steps per bar {D[:, 5].mean():.2f} | favourites {D[:, 8].mean():.1f}%, hard {D[hard, 8].mean():.1f}% | different rhythms per 100 bars {D[:, 1].mean():.1f} | bar same as before {D[:, 0].mean():.3f} | "
                  f"hard: 16ths {s16(G):.1f}% | steps between the sixteenths (triplets, swing): all {tr(G, np.ones(len(G), bool)):.2f}%, hard {tr(G, hard):.2f}%", flush=True)
        print(f"{len(human)} validation charts of {len(keep)} songs, model alone on human bar lines, each level building on the model's own easier chart, style strength 1.5")
        show("human charts", human) if False else None
        Dh_ = Dh; tr_h = 100 * sum(bars.pop(np.maximum(p, 0) & ~six).sum() for p in human) / sum(bars.pop(np.maximum(p, 0)).sum() for p in human)
        print(f"  human charts: steps per bar {Dh[:, 5].mean():.2f} | favourites {Dh[:, 8].mean():.1f}%, hard {Dh[hard, 8].mean():.1f}% | different rhythms per 100 bars {Dh[:, 1].mean():.1f} | bar same as before {Dh[:, 0].mean():.3f} | steps between the sixteenths: all {tr_h:.2f}%")
        show("b3 (whole bars)", [g for _, g in res3])
        m5, ck5, rows5 = setup("b5", "data/bars24h", 24); res5 = chain(m5, ck5, [r for r in rows5 if r["song"] in keep], 24, keep)
        assert [r["song"] for r, _ in res5] == [r["song"] for r, _ in res3] and [r["meter"] for r, _ in res5] == [r["meter"] for r, _ in res3]
        show("b5 (half bars)", [whole(g) for _, g in res5])
