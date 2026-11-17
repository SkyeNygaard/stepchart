"""The whole pipeline on held-out songs of the NEW kinds of music (rap, K-pop, rock, other new; test split, charts in
sync with their audio), each written as the site writes an upload (arcade style) and asked for the numbers the fan's
own charts carry. Per kind: overlap of our steps with the fan's chart of that number (within 20 ms), steps per human
step, charts with over 6 s without a step (ours | the fan's), stray steps per 100 (ours | the fan's).
  python research/scratch/kind_e2e.py list                               which songs (CPU)
  python research/scratch/kind_e2e.py run <tag> [n] [setting=value ...]  GPU; writes runs/kind_e2e_<tag>.json (n: songs a kind, for a trial)
  python research/scratch/kind_e2e.py table name=tag,tag [...]           CPU"""
import sys, json, pickle, pathlib, shutil, numpy as np
sys.path[:0] = ["src", "research/scratch"]
from place import usable, prf, FPS
from kinds import kind
CAP = {"rap": 26, "kpop": 18, "rock": 15, "other new": 20}
lv = lambda c: c.get("level", c["meter"])
ok = lambda c: c["slot"] < 5 and 1 <= lv(c) <= 19 and c["is_step"].sum() >= 16

def songs(n=None):
    G = {}
    for s in pickle.load(open("data/index.pkl", "rb")):
        if s["split"] == "test" and usable(s) and s.get("q", 1) > 0 and kind(s) in CAP and pathlib.Path(s["audio"]).exists() and any(ok(c) for c in s["charts"]):
            G.setdefault(kind(s), []).append(s)
    return {k: v[::max(1, len(v) // CAP[k])][:n or CAP[k]] for k, v in G.items()}

def rest(t):
    """longest stretch without a step, s; share of steps with no other step within 2 s either side"""
    t = np.unique(np.round(np.asarray(t, float), 2)); g = np.diff(t)
    lone = np.r_[np.inf, g] > 2.0; lone &= np.r_[g, np.inf] > 2.0
    return float(g.max()), float(lone.mean())

if sys.argv[1] == "list":
    for k, ss in songs().items():
        cs = [c for s in ss for c in s["charts"] if ok(c)]
        print(f"{k:10s} {len(ss):3d} songs, {len(cs):3d} charts, numbers {np.percentile([lv(c) for c in cs], [10, 50, 90]).round().astype(int).tolist()} (10/50/90%), "
              f"with a 'level' of their own {np.mean(['level' in c for c in cs]):.0%}, styles {sorted({s['style'] for s in ss})}, typical length {np.median([s['charts'][0]['t'][-1] for s in ss]) / 60:.1f} min")
elif sys.argv[1] == "run":
    import torch
    from arrows import load_model as load_arrows
    from generate import make, load_placer
    from preview import chart_json
    tag, rest_args = sys.argv[2], sys.argv[3:]; n = int(rest_args.pop(0)) if rest_args and rest_args[0].isdigit() else None
    meta = json.load(open("runs/meta.json"))
    for kv in rest_args:
        k, v = kv.split("=", 1)
        try: meta[k] = json.loads(v)
        except ValueError: meta[k] = v
    if meta.pop("filter", False):                                 # filter=true: the "only where a sound starts" filter on, levels as asked (see e2e_with.py)
        import generate; _br = generate.bar_rhythms
        def _filtered(meta_, wanted, probs, grid, *x, **kw): return (yield from _br(meta_, wanted, probs, grid, *x[:3], True, *x[4:], **kw))
        generate.bar_rhythms = _filtered
    dev = torch.device("mps"); models = (load_placer(meta["placer"], dev)[0], load_arrows(meta["arrows"], dev))
    out = pathlib.Path(f"runs/kind_e2e_{tag}"); shutil.rmtree(out, ignore_errors=True); rows = []
    for k, ss in songs(n).items():
        for s in ss:
            want = sorted({lv(c) for c in s["charts"] if ok(c)})
            info = make(s["audio"], title=s["id"], out=out, style="ddr_ac", meta=meta, models=models, dev=dev, levels=want, honest=False, crop=0, seed=int(meta.get("seed", 0)))
            gen = {c["meter"]: c for c in chart_json(next(pathlib.Path(info["folder"]).glob("*.sm")))["charts"]}
            for c in s["charts"]:
                g = gen.get(lv(c))
                if not ok(c) or g is None or len(g["notes"]) < 2: continue
                ht = c["t"][c["is_step"]] + s["lag"] / 100; gt = np.array([x[0] for x in g["notes"]])
                ref, est = np.round(ht * FPS), np.unique(np.round(gt * FPS))
                rows.append({"kind": k, "id": s["id"], "level": int(lv(c)), "f20": prf(ref, est)[2], "f50": prf(ref, est, 5)[2], "n_human": len(ref), "n_gen": len(est), "human": rest(ht), "gen": rest(gt)})
        print(k, "done:", len(rows), "charts so far", flush=True)
    json.dump(rows, open(f"runs/kind_e2e_{tag}.json", "w")); shutil.rmtree(out, ignore_errors=True)
else:
    print("overlap with the fan's chart (20 ms) | (50 ms) | steps per human step, typical | charts with over 6 s without a step, ours / the fan's | stray steps per 100, ours / the fan's")
    for a in sys.argv[2:]:
        name, tags = a.split("=")
        for tag in tags.split(","):
            rows = json.load(open(f"runs/kind_e2e_{tag}.json")); print(f"{name} ({tag})")
            for k in [*CAP, "ALL NEW KINDS"]:
                r = [x for x in rows if k in (x["kind"], "ALL NEW KINDS")]
                if r: print(f"  {k:14s} {len(r):3d} charts: {np.mean([x['f20'] for x in r]):.3f} | {np.mean([x['f50'] for x in r]):.3f} | {np.median([x['n_gen'] / x['n_human'] for x in r]):.2f} | "
                            f"{sum(x['gen'][0] > 6 for x in r):3d} / {sum(x['human'][0] > 6 for x in r):3d} | {100 * np.mean([x['gen'][1] for x in r]):.2f} / {100 * np.mean([x['human'][1] for x in r]):.2f}")
