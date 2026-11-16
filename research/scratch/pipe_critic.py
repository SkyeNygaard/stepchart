"""A critic for WHOLE charts: the human chart (on its own bar lines) against what the whole pipeline writes for the same
song and level from the audio alone (our tempo grid, timing model, rhythm, arrows, freezes). The critics before this
saw our rhythm and arrow models writing on the human chart's bar lines; this one sees everything a player gets.
Kept runs: python src/endtoend.py <songs> <split> keep=true, then move songs_eval/ somewhere (runs/eval_...).

  python pipe_critic.py train <name> <steps> <split>:<folder> [...] -- <split>:<folder> [...]
        learn from the kept runs before "--", pick the best round on those after it -> runs/<name>/best.pt
  python pipe_critic.py keyed <name> <split>:<folder> [...]
        how often it ranks the human chart above ours, and the same with one thing removed from both sides; plus the
        control "the human chart moved onto OUR tempo grid": if the critic takes that for one of ours, it is reading
        the grid, not the charting."""
import sys, json, pickle, pathlib, numpy as np, torch
sys.path.insert(0, "src")
import critic, bars
from sklearn.metrics import roc_auc_score
W, CK = critic.W, {"arrows": True}


def pairs(split, folder, onours=False):
    """[(human picture, our picture)] of a kept run; a picture = (grid [bars, 48, 4], audio features, first bar, level
    index, difficulty). onours: a third picture per pair - the HUMAN chart on our tempo grid with our grid's audio."""
    from arrows import chart_arrays, dur_beats
    from preview import chart_json
    from generate import intensity
    ours = critic.folder_charts(folder); rc = critic.rows_charts(split); H = pickle.load(open(critic.DATA / f"{split}_human.pkl", "rb")); A = pickle.load(open(critic.DATA / f"{split}_arc.pkl", "rb"))
    lv = {(sid, m): k for (sid, k), (_, _, _, m, _) in ours.items()}; out = []; grid = {}
    dirs = {json.load(open(d / "info.json"))["title"]: d for d in pathlib.Path(folder).iterdir() if (d / "info.json").exists()} if onours else {}
    for i, (r, s, c) in enumerate(rc):
        if (r["song"], r["meter"]) not in lv or len(H[i]) < 4:
            continue
        pair = [(H[i], critic.feats4(r["feats"], A[i]), r["b0"], r["meter"], r["slot"]), ours[(r["song"], lv[(r["song"], r["meter"])])]]
        if onours:
            if s["id"] not in grid:
                bt = np.array([b[0] for b in chart_json(next(dirs[s["id"]].glob("*.sm")))["beats"]]); mel = np.load(f"data/feat/{s['id']}.npy", mmap_mode="r")
                grid[s["id"]] = (bt, bars.onset_z(mel, len(mel)), intensity(mel), len(mel))
            bt, z, arc, T = grid[s["id"]]; nbt = np.arange(len(bt)); a = chart_arrays(c); steps = []
            for t, st, du in zip(a["t"] + s["lag"] / 100, a["state"].tolist(), a["dur"].tolist()):
                b = round(float(np.interp(t, bt, nbt)) * 48) / 48
                steps.append((b, st, [float(np.interp(t + dur_beats(int(d)) * 60 / c["bpm_max"], bt, nbt)) - b if d >= 0 else 0.0 for d in du]))
            b0 = int(np.floor(steps[0][0] / 4 + 1e-6)); nb = int(np.floor(steps[-1][0] / 4 + 1e-6)) + 1 - b0
            fr = np.clip(np.round(np.interp(4 * b0 + np.arange(nb * 48) / 12.0, nbt, bt) * 100).astype(int), 0, T - 1); zz = bars.near(z, fr)
            f = np.stack([np.zeros_like(zz), np.clip(zz, -2, 6), zz > 0.5, arc[fr]], 1).reshape(nb, 48, 4).astype(np.float16)
            pair.append((critic.steps_grid(steps, b0, nb), f, b0, r["meter"], r["slot"]))
        # Both sides are told the same level and difficulty name (ours is named after its level's usual difficulty, which a
        # critic could read off: 40% of test pairs differ), and bars are counted from each chart's own first bar (our grid
        # and the human's number their bars from different places; nobody playing sees a bar's number).
        out.append(tuple((g, f, 0, r["meter"], r["slot"]) for g, f, *_ in pair))
    return out


def load(specs, **kw):
    return [p for sp in specs for p in pairs(*sp.split(":", 1), **kw)]


def auc(model, P, fn=lambda pic: pic, dev="cpu", side=1):
    h = critic.score(model, CK, [fn(p[0]) for p in P], dev); o = critic.score(model, CK, [fn(p[side]) for p in P], dev)
    return float(roc_auc_score(np.r_[np.ones(len(h)), np.zeros(len(o))], np.r_[h, o]))


def train(name, steps, P, V, batch=96, lr=3e-4):
    import torch.nn.functional as F
    dev = torch.device("mps"); model = critic.build(critic.dim(True)).to(dev); rng = np.random.default_rng(0)
    opt = torch.optim.AdamW(model.parameters(), lr, weight_decay=0.01); sched = torch.optim.lr_scheduler.OneCycleLR(opt, lr, total_steps=steps, pct_start=0.05)
    out = pathlib.Path(f"runs/{name}"); out.mkdir(parents=True, exist_ok=True); best = 0.0
    print(f"{len(P)} pairs to learn from, {len(V)} to choose the round on", flush=True)
    for step in range(1, steps + 1):
        X = []
        for _ in range(batch):
            fake = rng.random() < 0.5; g, f, b0, meter, slot = P[int(rng.integers(len(P)))][int(fake)]
            for m in critic.MIRROR:
                if rng.random() < 0.5:
                    g = g[..., m]
            X.append((*critic.window(g, f, b0, int(rng.integers(0, max(len(g) - W, 0) + 1)), True), meter, slot, np.float32(not fake)))
        x, ph, real, m, s, y = (torch.from_numpy(np.stack([np.asarray(r[q]) for r in X])).to(dev) for q in range(6)); model.train()
        bar = model(x, ph, m, s, real); mean = (bar * real).sum(1) / real.sum(1).clamp(min=1)
        loss = F.binary_cross_entropy_with_logits(mean, y) + 0.5 * (F.binary_cross_entropy_with_logits(bar, y[:, None].expand_as(bar), reduction="none") * real).sum() / real.sum()
        opt.zero_grad(); loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0); opt.step(); sched.step()
        if step % 500 == 0 or step == steps:
            model.eval(); v = auc(model, V, dev=dev); print(f"step {step} loss {loss.item():.3f} | on the charts it does not learn from: human ranked above ours {v:.3f}", flush=True)
            if v >= best:
                best = v; torch.save({"model": model.state_dict(), "arrows": True, "kinds": {"pipeline": 1.0}, "step": step, "val": v}, out / "best.pt")


def taps(g): g = g.copy(); g[g == 2] = 1; g[g == 3] = 0; return g
def nolen(g): g = g.copy(); g[g == 3] = 0; return g
def single(g):
    g = g.copy(); flat = g.reshape(-1, 4)
    for r in np.flatnonzero(np.isin(flat, (1, 2)).sum(1) >= 2):
        keep = np.flatnonzero(np.isin(flat[r], (1, 2)))[0]; v = flat[r, keep]; flat[r][np.isin(flat[r], (1, 2))] = 0; flat[r, keep] = v
    return g


if __name__ == "__main__":
    cmd, name = sys.argv[1], sys.argv[2]
    if cmd == "train":
        k = sys.argv.index("--"); train(name, int(sys.argv[3]), load(sys.argv[4:k]), load(sys.argv[k + 1:]))
    else:
        model, _ = critic.load_model(name, "cpu"); rng = np.random.default_rng(0)
        on = lambda fg=None, ff=None: (lambda p: ((fg(p[0]) if fg else p[0]), (ff(p[1]) if ff else p[1]), *p[2:]))
        quiet = lambda f: np.zeros_like(f)
        for spec in sys.argv[3:]:
            P = load([spec], onours=True); slot = np.array([p[0][4] for p in P])
            print(f"\n{spec}: {len(P)} charts. Whole-chart critic {name} ranks the human chart above ours {auc(model, P):.3f}"
                  f"  (Beginner-Easy {auc(model, [p for p, s in zip(P, slot) if s < 2]):.3f}, Medium {auc(model, [p for p, s in zip(P, slot) if s == 2]):.3f}, Hard-Challenge {auc(model, [p for p, s in zip(P, slot) if s > 2]):.3f})")
            print(f"  control - the human chart ranked above THE SAME human chart moved onto our tempo grid: {auc(model, P, side=2):.3f}   (0.5 = the grid is not what it reads)")
            print(f"  the human chart on our grid ranked above ours (both on our grid, so only the charting differs): {roc_auc_score(np.r_[np.ones(len(P)), np.zeros(len(P))], np.r_[critic.score(model, CK, [p[2] for p in P], 'cpu'), critic.score(model, CK, [p[1] for p in P], 'cpu')]):.3f}")
            print("  with one thing removed from both sides:")
            for label, fn in (("freezes turned into taps", on(taps)), ("freeze lengths hidden", on(nolen)), ("jumps cut to one panel", on(single)), ("freezes into taps and jumps cut", on(lambda g: single(taps(g)))),
                              ("arrows scrambled, rhythm kept", on(lambda g: critic.damage("arrows", g, rng))), ("audio silenced", on(None, quiet)),
                              ("bars in a random order (audio moved with them)", lambda p: (lambda k: (p[0][k], p[1][k], *p[2:]))(rng.permutation(len(p[0])))),
                              ("only the rhythm and no audio", on(lambda g: critic.damage("arrows", g, rng), quiet)),
                              ("which panel is which shuffled per chart (pattern kept)", on(lambda g: g[..., rng.permutation(4)])),
                              ("the song's intensity hidden (where sounds start kept)", on(None, lambda f: f * np.array([1, 1, 1, 0], f.dtype))),
                              ("where sounds start hidden (intensity kept)", on(None, lambda f: f * np.array([1, 0, 0, 1], f.dtype))),
                              ("audio moved one bar late", on(None, lambda f: np.roll(f, 1, 0)))):
                print(f"      {label:56s} {auc(model, P, fn):.3f}")
