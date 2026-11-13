"""The timing benchmark, one protocol for every model.

  python src/bench.py <model> <mode>
     v1 / v2 models:  mode = typical (told a typical density for the difficulty) | told (told the chart's own density)
     v3 models:       mode = slot (told difficulty only) | level (also level number + pack) | told (also density)

Score = F1 with one-to-one matching inside 20 ms, averaged over charts. One threshold per difficulty, chosen on
validation songs, then frozen. Reported on
  GOLD       the official charts among the benchmark songs - the best-made data, reported first (src/quality.py)
  BENCHMARK  the 172 test songs frozen in data/benchmark_test_ids.json (unchanged since the first model)
  POP        test songs from the pop packs added later (src/packs.py: POP), minus the rejected Dance Praise packs
Also saves every chart's raw probabilities to runs/<model>/probs_<mode>.pkl for offline experiments."""
import json, pathlib, pickle, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np, torch
from place import index, usable, song_inputs, onset_frames, peaks, prf, predict, typical_nps, load_model as load2, STYLES
from packs import POP_PACKS, FANMIX

NAMES = ["Beginner", "Easy", "Medium", "Hard", "Challenge", "Edit"]


def tune(val, ref):
    grid = np.arange(0.05, 0.9, 0.0125)
    thr = {}
    for slot in range(6):
        sub = [k for k in val if k[2] == slot]
        thr[slot] = float(grid[int(np.argmax([np.mean([prf(ref[k], peaks(val[k], t)[0])[2] for k in sub]) for t in grid]))]) if sub else 0.3
    return thr


def table(title, keys, prob, ref, thr):
    rows = []
    for k in keys:
        est = peaks(prob[k], thr[k[2]])[0]
        p, r, f = prf(ref[k], est)
        rows.append({"id": k[1], "slot": k[2], "p": p, "r": r, "f20": f, "f50": prf(ref[k], est, 5)[2], "f20_topn": prf(ref[k], peaks(prob[k], count=len(ref[k]))[0])[2]})
    m = lambda rs, key: np.mean([x[key] for x in rs]) if rs else float("nan")
    print(f"\n{title}: {len(rows)} charts from {len({x['id'] for x in rows})} songs")
    print(f"{'':10s} {'charts':>6s} {'prec':>6s} {'recall':>6s} {'F1@20ms':>8s} {'F1@50ms':>8s} {'if told count':>13s}")
    for name, rs in [("ALL", rows)] + [(NAMES[s], [x for x in rows if x["slot"] == s]) for s in range(5)]:
        print(f"{name:10s} {len(rs):6d} {m(rs, 'p'):6.3f} {m(rs, 'r'):6.3f} {m(rs, 'f20'):8.3f} {m(rs, 'f50'):8.3f} {m(rs, 'f20_topn'):13.3f}")
    return rows


def confidence_rule(prob, ref, val_keys):
    """A better way to decide than one cut-off: learn on validation charts how often a peak of a given height is a real
    step, then for each chart keep the k strongest peaks with k chosen to maximise the expected score
    2 x (sum of the kept peaks' chances) / (k + expected number of steps). Charts the model is sure about get more steps,
    charts it is unsure about get fewer. Returns a function chart key -> chosen frames."""
    pk = {k: peaks(prob[k], 0.02) for k in prob}
    cal = {}
    for sl in range(6):
        ks = [k for k in val_keys if k[2] == sl]
        if not ks:
            continue
        x = np.concatenate([pk[k][1] for k in ks])
        y = np.concatenate([[np.abs(ref[k] - i).min() <= 2 if len(ref[k]) else False for i in pk[k][0]] for k in ks]).astype(float)
        edges = np.quantile(x, np.linspace(0, 1, 41))
        pts = [(x[m].mean(), y[m].mean()) for a, b in zip(edges[:-1], edges[1:]) for m in [(x >= a) & (x <= b)] if m.any()]
        cal[sl] = (np.array([p[0] for p in pts]), np.maximum.accumulate(np.array([p[1] for p in pts])))
    def choose(k, scale):
        idx, st = pk[k]
        if not len(idx):
            return idx
        p = np.interp(st, *cal.get(k[2], cal[max(cal)])); order = np.argsort(-p); ps = p[order]
        gain = 2 * np.cumsum(ps) / (np.arange(1, len(ps) + 1) + scale * ps.sum())
        return np.sort(idx[order[: int(gain.argmax()) + 1]])
    scale = max((np.mean([prf(ref[k], choose(k, x))[2] for k in val_keys]), x) for x in (0.8, 0.9, 1.0, 1.1))[1]
    return lambda k: choose(k, scale)


if __name__ == "__main__":
    name, mode = sys.argv[1], sys.argv[2]
    dev = torch.device("mps")
    S = [s for s in index() if s["split"] in ("val", "test") and usable(s) and s["pack"] not in FANMIX]   # fan-made DDR mixes were added after this benchmark was set
    if (pathlib.Path("runs") / name / "best.pt").exists() and "n_packs" in torch.load(f"runs/{name}/best.pt", map_location="cpu"):
        from place3 import load_model, predict3, condition
        model, ck = load_model(name, dev)
        run = lambda s, c, mel, beat: predict3(model, mel, beat, c["slot"], STYLES[s["style"]], dev, *condition(s, c, mode, ck.get("level_key", "meter")))
    else:
        model, ck = load2(name, dev)
        typ = typical_nps()
        run = lambda s, c, mel, beat: predict(model, mel, beat, c["slot"], STYLES[s["style"]], c["nps"] if mode == "told" else typ.get((s["style"], c["slot"]), c["nps"]), dev)
    prob, ref, info = {}, {}, {}
    for s in S:
        mel, beat = song_inputs(s)
        for c in s["charts"]:
            k = (s["split"], s["id"], c["slot"])
            prob[k], ref[k], info[k] = run(s, c, mel, beat), onset_frames(s, c), s
    pickle.dump({k: v.astype(np.float16) for k, v in prob.items()}, open(f"runs/{name}/probs_{mode}.pkl", "wb"))
    thr = tune({k: v for k, v in prob.items() if k[0] == "val"}, ref)
    bench_ids = set(json.load(open("data/benchmark_test_ids.json")))
    print(f"{name}, mode '{mode}', checkpoint step {ck['step']}; thresholds {({NAMES[k]: round(v, 3) for k, v in thr.items()})}")
    test = [k for k in prob if k[0] == "test"]
    out = {"thresholds": thr, "step": ck["step"],
           "gold": table("GOLD: official charts among the benchmark songs (arcade + console DDR, In The Groove)", [k for k in test if k[1] in bench_ids and info[k].get("gold")], prob, ref, thr),
           "benchmark": table("BENCHMARK (172 frozen test songs)", [k for k in test if k[1] in bench_ids], prob, ref, thr),
           "pop": table("POP test songs", [k for k in test if info[k]["pack"] in POP_PACKS and info[k].get("q", 1) > 0], prob, ref, thr)}
    rule = confidence_rule(prob, ref, [k for k in prob if k[0] == "val"])
    print("\nWith the per-chart confidence rule instead of one cut-off per difficulty (F1@20ms):")
    for label, keys in (("GOLD", [k for k in test if k[1] in bench_ids and info[k].get("gold")]), ("BENCHMARK", [k for k in test if k[1] in bench_ids]),
                        ("POP", [k for k in test if info[k]["pack"] in POP_PACKS and info[k].get("q", 1) > 0])):
        f = [prf(ref[k], rule(k))[2] for k in keys]
        out[label.lower() + "_confidence_rule"] = float(np.mean(f))
        print(f"  {label:10s} {np.mean(f):.3f}   by difficulty: " + "  ".join(f"{NAMES[sl][:4]} {np.mean([x for x, k in zip(f, keys) if k[2] == sl]):.3f}" for sl in range(5)))
    json.dump(out, open(f"runs/{name}/bench_{mode}.json", "w"))
