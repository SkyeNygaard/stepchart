"""A critic that reads the chart itself and says "human" or "not" - the discriminator of a generative adversarial
setup, used here as a yardstick and to choose between the generator's drafts (README, Results 17).

It sees 16 bars at a time: for each of a bar's 48 positions the four panels (tap / freeze start / being held) and what
the song does there (how sharply the loudness rises, whether something audibly starts), plus the level. Human charts
come from the packs. Fakes are of three kinds, so that it cannot get by on recognising our generator's fingerprints:
  gen     our models alone on the human chart's own bar lines (nothing but the charting differs: same song, same
          grid, same converter from steps to this picture)
  damage  the human chart wrecked on purpose (DAMAGE below)
  other   the human chart laid over another song's audio
  python src/critic.py grids                         human charts as pictures -> data/critic/<split>_human.pkl        CPU
  python src/critic.py fakes <split> [charts] [dev]  our models' charts for the same songs -> <split>_fake.pkl        GPU
  python src/critic.py train --name c1 [--rhythm] [--kinds gen,arrows,...] [--steps 6000] [--device mps]
  python src/critic.py eval --name c1                how well it tells each kind of fake from human, validation songs
  python src/critic.py pipeline c1 <folder>          the same for a kept whole-pipeline test run (endtoend.py ... keep=true)
  python src/critic.py check                         self-check
"""
import sys, json, pickle, pathlib, argparse
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import bars

DATA = pathlib.Path("data/critic")
W = 16                                                            # bars seen at once
DAMAGE = ("arrows", "shuffle", "loop", "shift", "roll", "thin", "thick", "jumps")
MIRROR = ([3, 1, 2, 0], [0, 2, 1, 3])                             # left <-> right, up <-> down: a mirrored chart is as human as the chart
dim = lambda arrows: 48 * ((12 if arrows else 1) + 3)             # inputs per bar: per position the panels (or "a step here") and three things about the audio


def steps_grid(steps, b0, nb):
    """A chart as a picture [bars, 48, 4]: per position and panel 0 nothing, 1 tap, 2 freeze start, 3 still held.
    steps: (beat, state of the 4 panels, freeze length in beats per panel), as arrows.arrow_steps returns them. Human
    charts and ours both come through here."""
    g = np.zeros((nb * 48, 4), np.uint8)
    for beat, st, hl in steps:
        q = int(round(beat * 12)) - 48 * b0
        if not 0 <= q < len(g):
            continue
        for p in range(4):
            if st[p]:
                g[q, p] = st[p]
                if st[p] == 2:
                    e = min(q + int(round(hl[p] * 12)), len(g)); g[q + 1:e, p] = np.where(g[q + 1:e, p] == 0, 3, g[q + 1:e, p])
    return g.reshape(nb, 48, 4)


def human_steps(c):
    """An index chart as arrow_steps-style steps (freeze lengths in the arrow model's length classes, as ours are)."""
    from arrows import chart_arrays, dur_beats
    a = chart_arrays(c)
    return [(float(b), st, [dur_beats(int(d)) if d >= 0 else 0.0 for d in du]) for b, st, du in zip(a["beat"], a["state"].tolist(), a["dur"].tolist())]


def rows_charts(split):
    """The prepared charts of a split (data/bars48, bars.prep) with the index records they were made from: (row, song, chart)."""
    from place import index, usable
    from packs import FANMIX
    rows = pickle.load(open(f"data/bars48/{split}.pkl", "rb")); out = []; it = iter(rows); have = {r["song"] for r in rows}
    for s in index():                                           # (the songs data/bars48 was made from: songs given beat files later are not in it)
        if not (usable(s) and s.get("q", 1) > 0 and s["pack"] not in FANMIX and s["split"] == split and s["id"] in have):
            continue
        for c in s["charts"]:
            if c["slot"] > 4 or c["n_stops"] or c["is_step"].sum() < 16:
                continue
            r = next(it); assert r["song"] == s["id"] and r["slot"] == c["slot"], "data/bars48 no longer lines up with the index"
            out.append((r, s, c))
    assert len(out) == len(rows)
    return out


def damage(kind, g, rng):
    """A chart [bars, 48, 4] wrecked in one named way."""
    nb = len(g); g = g.copy(); flat = g.reshape(-1, 4); rows = np.flatnonzero(((flat == 1) | (flat == 2)).any(1))
    if kind == "arrows":                                          # same rhythm, panels at random
        out = np.zeros_like(flat); out[rows, rng.integers(0, 4, len(rows))] = 1
        return out.reshape(nb, 48, 4)
    if kind == "shuffle":                                         # the bars in a random order
        return g[rng.permutation(nb)]
    if kind == "loop":                                            # four bars over and over
        a = int(rng.integers(0, max(nb - 3, 1)))
        return np.concatenate([g[a:a + 4]] * (nb // 4 + 1))[:nb]
    if kind == "shift":                                           # everything a sixteenth note late
        return np.roll(flat, 3, 0).reshape(nb, 48, 4)
    if kind == "roll":                                            # the right chart over the wrong part of the song
        return np.roll(g, int(rng.integers(max(nb // 4, 1), max(3 * nb // 4, 2))), 0)
    if kind == "thin":                                            # three steps in ten gone
        flat[rng.choice(rows, int(0.3 * len(rows)), replace=False)] = 0
    elif kind == "thick":                                         # a third more steps, on random sixteenths
        free = np.setdiff1d(np.arange(0, len(flat), 3), rows); add = rng.choice(free, min(len(rows) // 3, len(free)), replace=False)
        flat[add, rng.integers(0, 4, len(add))] = 1
    elif kind == "jumps":                                         # every third tap becomes a jump
        for r in rows[rng.random(len(rows)) < 0.33]:
            if (flat[r] > 0).sum() == 1:
                flat[r, rng.choice(np.flatnonzero(flat[r] == 0))] = 1
    return g


def encode(g, f, arrows=True):
    """A stretch of chart as the network sees it [bars, 48 * k]: the panels (or, rhythm only, "a step here") and the audio.
    f [bars, 48, 4]: bars.position_feats (timing model's opinion, loudness rise, "something audibly starts") and, fourth,
    how intense the song is there (generate.intensity; feats4). The first column is NOT shown - a critic that sees the
    timing model's own opinion learns "ours agree with our model", and it changes whenever the timing model does."""
    aud = np.stack([np.clip(f[..., 1].astype(np.float32), -2, 6) / 2, f[..., 2].astype(np.float32), f[..., 3].astype(np.float32) / 2], -1)
    x = (g[..., None] == np.arange(1, 4)).reshape(*g.shape[:2], 12) if arrows else ((g == 1) | (g == 2)).any(-1, keepdims=True)
    return np.concatenate([x.astype(np.float32), aud], -1).reshape(len(g), -1)


def build(dim, d=192, layers=4, heads=4):
    import torch, torch.nn as nn

    class Critic(nn.Module):
        """Three convolutions read the positions in order (48 a bar -> sixteenths -> eighths -> quarter notes), so that
        what follows what - the same panel twice, a jump inside a run - is seen directly; a transformer then looks across
        the stretch's 64 quarter notes. (A first version that fed each bar in as one flat vector learned random arrows
        from real ones only 67-78% of the time.)"""
        def __init__(self):
            super().__init__()
            k = dim // 48; act = nn.GELU()
            self.conv = nn.Sequential(nn.Conv1d(k, 64, 7, 3, 3), act, nn.Conv1d(64, 128, 5, 2, 2), act, nn.Conv1d(128, d, 5, 2, 2), act)
            self.pos, self.phase, self.meter, self.slot = nn.Embedding(4 * W, d), nn.Embedding(4, d), nn.Embedding(26, d), nn.Embedding(6, d)
            self.tf = nn.TransformerEncoder(nn.TransformerEncoderLayer(d, heads, 4 * d, 0.1, "gelu", batch_first=True, norm_first=True), layers)
            self.norm, self.out = nn.LayerNorm(d), nn.Linear(d, 1)

        def forward(self, x, phase, meter, slot, real):
            """x [B, W, dim], phase [B, W], meter [B], slot [B], real [B, W] (False = padding) -> per-bar scores [B, W]
            (above 0 = looks human); a stretch's score is their mean over its real bars."""
            B, n = x.shape[:2]; h = self.conv(x.reshape(B, n * 48, -1).transpose(1, 2)).transpose(1, 2)        # [B, 4 n, d]
            h = h + self.pos(torch.arange(4 * n, device=x.device))[None] + self.phase(phase).repeat_interleave(4, 1) + (self.meter(meter) + self.slot(slot))[:, None]
            h = self.tf(h, src_key_padding_mask=~real.repeat_interleave(4, 1))
            return self.out(self.norm(h))[..., 0].reshape(B, n, 4).mean(2)
    return Critic()


def window(g, f, b0, a, arrows):
    """Bars a..a+W-1 of a chart, padded to W: (x, phase, real)."""
    n = min(W, len(g) - a); x = np.zeros((W, dim(arrows)), np.float32); x[:n] = encode(g[a:a + n], f[a:a + n], arrows)
    return x, ((b0 + a + np.arange(W)) % 4).astype(np.int64), np.arange(W) < n


class Stretches:
    """Training examples: half human, half fake (kinds: which fakes, with weights)."""
    def __init__(self, split, kinds, arrows=True, n=1 << 30):
        import torch
        self.rows = pickle.load(open(f"data/bars48/{split}.pkl", "rb")); self.human = pickle.load(open(DATA / f"{split}_human.pkl", "rb"))
        f = DATA / f"{split}_fake.pkl"; self.fake = pickle.load(open(f, "rb")) if f.exists() else {}; self.arc = pickle.load(open(DATA / f"{split}_arc.pkl", "rb"))
        self.have = np.array(sorted(self.fake)); self.kinds, self.arrows, self.n = dict(kinds), arrows, n
        self.ok = np.array([i for i, g in enumerate(self.human) if len(g) >= 4])

    def __len__(self):
        return self.n

    def chart(self, i, kind, rng):
        """(picture, audio features) of chart i as a `kind` ("human", a model's name, a damage, "other")."""
        r, g, f = self.rows[i], self.human[i], feats4(self.rows[i]["feats"], self.arc[i])
        if kind == "other":                                       # another song's audio under this chart
            j = int(rng.choice(self.ok)); o = feats4(self.rows[j]["feats"], self.arc[j]); k = int(rng.integers(0, max(len(o) - len(g), 0) + 1)); o = o[k:k + len(g)]
            f = np.concatenate([o, np.zeros((len(g) - len(o), 48, 4), o.dtype)]) if len(o) < len(g) else o
        elif kind in DAMAGE:
            g = damage(kind, g, rng)
        elif kind != "human":
            g = self.fake[i][kind]
        return g, f

    def __getitem__(self, _):
        import torch
        rng = np.random.default_rng(); fake = rng.random() < 0.5
        kind = "human" if not fake else str(rng.choice(list(self.kinds), p=np.array(list(self.kinds.values())) / sum(self.kinds.values())))
        gen = kind not in DAMAGE and kind not in ("human", "other")
        i = int(rng.choice(self.have if gen else self.ok)); r = self.rows[i]
        g, f = self.chart(i, kind, rng)
        for m in MIRROR:
            if rng.random() < 0.5:
                g = g[..., m]
        x, phase, real = window(g, f, r["b0"], int(rng.integers(0, max(len(g) - W, 0) + 1)), self.arrows)
        return x, phase, np.int64(r["meter"]), np.int64(r["slot"]), real, np.float32(not fake)


def load_model(name, dev):
    import torch
    ck = torch.load(f"runs/{name}/best.pt", map_location="cpu", weights_only=False)
    model = build(dim(ck["arrows"])).to(dev).eval(); model.load_state_dict(ck["model"])
    return model, ck


def score(model, ck, charts, dev, per_bar=False):
    """How human each chart looks to the critic: the mean score of its bars (above 0 = human), every bar judged in the
    middle of the 16-bar stretches that hold it. charts: (picture [bars, 48, 4], audio features [bars, 48, 4], first
    bar, level index, difficulty). per_bar: the bars' scores instead of their mean."""
    import torch
    X, meta, own = [], [], []
    for j, (g, f, b0, meter, slot) in enumerate(charts):
        for a in range(0, max(len(g) - W, 0) + 1, W // 2) if len(g) > W else [0]:
            X.append(window(g, f, b0, a, ck["arrows"])); meta.append((meter, slot)); own.append((j, a))
    tot = [np.zeros(len(c[0])) for c in charts]; cnt = [np.zeros(len(c[0])) for c in charts]
    with torch.no_grad():
        for k in range(0, len(X), 256):
            x, ph, real = (torch.from_numpy(np.stack([w[q] for w in X[k:k + 256]])).to(dev) for q in range(3))
            m, s = (torch.tensor([v[q] for v in meta[k:k + 256]], device=dev) for q in range(2))
            y = model(x, ph, m, s, real).float().cpu().numpy()
            for (j, a), row in zip(own[k:k + 256], y):
                n = min(W, len(tot[j]) - a); tot[j][a:a + n] += row[:n]; cnt[j][a:a + n] += 1
    bars_ = [t / np.maximum(c, 1) for t, c in zip(tot, cnt)]
    return bars_ if per_bar else np.array([b.mean() if len(b) else 0.0 for b in bars_])


def auc_table(model, ck, split, dev, kinds, max_charts=400, seed=0):
    """{kind: how often the critic ranks a human chart above that kind of fake of the same chart (0.5 = cannot tell)}."""
    from sklearn.metrics import roc_auc_score
    ds = Stretches(split, {"other": 1}, ck["arrows"]); rng = np.random.default_rng(seed)
    idx = ds.have if len(ds.have) else ds.ok; idx = idx[rng.permutation(len(idx))[:max_charts]]
    item = lambda i, k: (*ds.chart(int(i), k, rng), ds.rows[i]["b0"], ds.rows[i]["meter"], ds.rows[i]["slot"])
    h = score(model, ck, [item(i, "human") for i in idx], dev); out = {}
    for k in kinds:
        if k in DAMAGE or k == "other" or (len(ds.have) and k in ds.fake[int(ds.have[0])]):
            f = score(model, ck, [item(i, k) for i in idx], dev); out[k] = float(roc_auc_score(np.r_[np.ones(len(h)), np.zeros(len(f))], np.r_[h, f]))
    return out


def train(a):
    import torch, torch.nn.functional as F
    dev = torch.device(a.device); arrows = not a.rhythm
    kinds = {k.split(":")[0]: float(k.split(":")[1]) if ":" in k else 1.0 for k in a.kinds.split(",")}
    ds = Stretches("train", kinds, arrows); model = build(dim(arrows)).to(dev)
    opt = torch.optim.AdamW(model.parameters(), a.lr, weight_decay=0.01); sched = torch.optim.lr_scheduler.OneCycleLR(opt, a.lr, total_steps=a.steps, pct_start=0.05)
    dl = iter(torch.utils.data.DataLoader(ds, batch_size=a.batch, num_workers=0)); out = pathlib.Path(f"runs/{a.name}"); out.mkdir(parents=True, exist_ok=True)
    every = ("gen",) if False else tuple(dict.fromkeys(list(kinds) + list(DAMAGE) + ["other", "b5", "b3"])); best, run = 0.0, 0.0
    print(f"{sum(p.numel() for p in model.parameters()) / 1e6:.2f}M parameters; fakes it learns from: {kinds}; {len(ds.have)} charts with our models' versions", flush=True)
    for step in range(1, a.steps + 1):
        x, ph, m, s, real, y = (t.to(dev) for t in next(dl)); model.train()
        bar = model(x, ph, m, s, real); mean = (bar * real).sum(1) / real.sum(1).clamp(min=1)
        loss = F.binary_cross_entropy_with_logits(mean, y) + 0.5 * (F.binary_cross_entropy_with_logits(bar, y[:, None].expand_as(bar), reduction="none") * real).sum() / real.sum()
        opt.zero_grad(); loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0); opt.step(); sched.step(); run = 0.98 * run + 0.02 * loss.item() if step > 1 else loss.item()
        if step % a.eval_every == 0 or step == a.steps:
            model.eval(); ck = {"arrows": arrows, "kinds": kinds}; t = auc_table(model, ck, "val", dev, every, 200); learned = np.mean([v for k, v in t.items() if k in kinds])
            print(f"step {step} loss {run:.3f} | validation, human ranked above each fake: " + ", ".join(f"{k} {v:.3f}" for k, v in t.items()) + f" | those it learns from {learned:.3f}", flush=True)
            if learned >= best:
                best = learned; torch.save({"model": model.state_dict(), "arrows": arrows, "kinds": kinds, "step": step, "val": t}, out / "best.pt")


def frames(r, s, c):
    """The 10 ms frame of each of a prepared chart's positions [bars * 48] (the human chart's own clock, as bars.bar_view)."""
    gb = 4 * r["b0"] + np.arange(len(r["pat"]) * 48) / 12.0; spb = 60 / c["bpm_max"]; rb, rt = c["beat"], c["t"]; t = np.interp(gb, rb, rt)
    t = np.where(gb < rb[0], rt[0] - (rb[0] - gb) * spb, np.where(gb > rb[-1], rt[-1] + (gb - rb[-1]) * spb, t))
    return np.clip(np.round(t * 100).astype(int) + s["lag"], 0, s["frames"] - 1)


def feats4(f, arc):
    """bars.position_feats [bars, 48, 3] with the song's intensity at each position [bars, 48] as a fourth column."""
    return np.concatenate([f, np.asarray(arc, f.dtype)[..., None]], -1)


def make_grids():
    from generate import intensity
    DATA.mkdir(parents=True, exist_ok=True)
    for split in ("val", "test", "train"):
        rc = rows_charts(split); G = [steps_grid(human_steps(c), r["b0"], len(r["pat"])) for r, s, c in rc]; same = n = 0; arcs, song = [], (None, None)
        for r, s, c in rc:                                        # how intense the song is at each position (the mix's loudness, 2 s at a time)
            if song[0] != s["id"]:
                song = (s["id"], intensity(np.load(f"data/feat/{s['id']}.npy", mmap_mode="r")))
            arcs.append(song[1][np.clip(frames(r, s, c), 0, len(song[1]) - 1)].reshape(-1, 48).astype(np.float16))
        pickle.dump(arcs, open(DATA / f"{split}_arc.pkl", "wb"))
        for (r, s, c), g in zip(rc[:300], G):                     # the picture's rhythm must be the prepared chart's rhythm
            bits = (((g == 1) | (g == 2)).any(-1).astype(np.int64) << np.arange(48)).sum(1); ok = r["pat"] >= 0
            same += int((bits[ok] == r["pat"][ok]).sum()); n += int(ok.sum())
        assert same > 0.995 * n, (split, same, n)
        pickle.dump(G, open(DATA / f"{split}_human.pkl", "wb")); print(split, len(G), "charts;", f"{same / n:.4f} of bars identical to the prepared rhythm", flush=True)


def alone(name, rows, dev):
    """A bar model set up to write alone on prepared charts' bar lines with the generator's settings (style strength, each
    difficulty's own rhythms, Beginner and Easy on quarter and eighth notes) -> (model, checkpoint, the rows as the model
    takes them - half bars for a half-bar model -, chart(i, style code, easier=(row number, its rhythm) or None, seed))."""
    import halfbar
    model, ck = bars.load_model(name, dev); P = ck["P"]; U = 2 if P == 24 else 1; meta = json.load(open("runs/meta.json"))
    own = np.load(f"runs/{name}/stock.npz")["by_slot"].cumsum(1) >= meta["bars_own"]
    R = [dict(r, b0=2 * r["b0"], feats=np.ascontiguousarray(r["feats"]).reshape(-1, 24, 3), pat=halfbar.halves(r["pat"])) if U == 2 else r for r in rows]
    def chart(i, code, easier=None, seed=0):
        r = R[i]; n = len(r["pat"])
        coarse = None if r["slot"] > 1 else np.full(n, sum(1 << q for q in range(P) if q % (12 if r["slot"] == 0 else 6) == 0), np.int64)
        return dict(r, code=code, guide=meta.get("bars_guide", 1.0), own=own[:, r["slot"]], allowed=coarse, ctx=U * bars.CTX, seed=[seed, i],
                    below=np.zeros((n, P + 3), np.float32) if easier is None else bars.below_feats(easier[1], R[easier[0]]["b0"], R[easier[0]]["meter"], n, r["b0"], P))
    return model, ck, R, chart


def write_chain(name, rows, dev, seed=0, batch=160, human_below=False):
    """Rhythms from a bar model alone on the human charts' bar lines: each song's levels in turn, every level shown the
    model's own easier chart as in the generator (human_below: the human's instead, as in its training).
    -> one array of whole-bar rhythms per row."""
    import halfbar
    model, ck, R, chart = alone(name, rows, dev); U = 2 if ck["P"] == 24 else 1
    songs = {}
    for i, r in enumerate(R):
        songs.setdefault(r["song"], []).append(i)
    rng = np.random.default_rng(seed); out = {}; order = {s: sorted(ix, key=lambda i: R[i]["meter"]) for s, ix in songs.items()}
    code = {s: int(rng.choice(bars.NSTYLE, p=ck["styles"]["share"])) + 1 for s in songs}
    for depth in range(max(len(v) for v in order.values())):
        todo = [(s, ix[depth]) for s, ix in order.items() if len(ix) > depth]
        for k in range(0, len(todo), batch):
            prev = lambda s: None if not depth else (order[s][depth - 1], np.maximum(R[order[s][depth - 1]]["pat"], 0) if human_below else out[order[s][depth - 1]])
            charts = [chart(i, code[s], prev(s), seed) for s, i in todo[k:k + batch]]
            for (s, i), g in zip(todo[k:k + batch], bars.write_rhythms(model, ck, charts, dev, seed=seed)):
                out[i] = g
            print(f"  {name}: level {depth + 1} of each song, {min(k + batch, len(todo))} of {len(todo)} charts", flush=True)
    return [halfbar.whole(out[i]) if U == 2 else out[i] for i in range(len(R))]


def referee(model, ck, vocab, items, groups, unit=2, beta=2.0, seed=0):
    """For bars.rhythm_steps(resample=(every, this)): several drafts of one chart (the same number in `groups`) are
    compared on the critic's score of the 16 bars they wrote last, and each then carries on from a draft drawn with
    chance proportional to exp(beta * score); the best of a group always survives. The critic steers while the chart
    is written instead of choosing among finished charts (eight finished drafts are too few to choose from).
    items[j]: (audio features [bars, 48, 4], first bar, level index, difficulty); unit: rhythm choices per bar."""
    import torch
    vp = np.maximum(np.asarray(vocab), 0).astype(np.int64); rng = np.random.default_rng(seed); groups = np.asarray(groups); last = {}
    def fn(done, toks):
        X = []
        for t, (f, b0, meter, slot) in zip(toks, items):
            nb = min(done, len(t)) // unit; u = vp[t[:nb * unit]]; pat = u if unit == 1 else u[0::2] | (u[1::2] << 24)
            g = np.zeros((nb, 48, 4), np.uint8); g[..., 0] = (pat[:, None] >> np.arange(48)) & 1; X.append(window(g, f[:nb], b0, max(nb - W, 0), ck["arrows"]))
        with torch.no_grad():
            x, ph, real = (torch.from_numpy(np.stack([w[q] for w in X])) for q in range(3))
            y = model(x, ph, torch.tensor([it[2] for it in items]), torch.tensor([it[3] for it in items]), real).float().numpy()
        sc = np.array([(row * w[2]).sum() / max(w[2].sum(), 1) for row, w in zip(y, X)])
        src = np.arange(len(toks)); last["scores"] = sc
        for gid in np.unique(groups):
            m = np.flatnonzero(groups == gid)
            if len(m) > 1:
                w = np.exp(beta * (sc[m] - sc[m].max())); pick = m[rng.choice(len(m), len(m), p=w / w.sum())]; pick[0] = m[sc[m].argmax()]; src[m] = pick
        return src
    fn.last = last
    return fn


def write_arrows(rc, pats, dev, seed=0, batch=96):
    """Arrows from the arrow model, with the generator's settings, for rhythms on the human charts' bar lines.
    rc: rows_charts(...); pats: a whole-bar rhythm array per row. -> a picture per row."""
    from arrows import load_model as load_arrows, write_arrows_many, step_audio
    from place3 import meter_index
    from generate import style_shares
    meta = json.load(open("runs/meta.json")); model = load_arrows(meta["arrows"], dev)
    kw = dict(jump_bias=meta["jump_bias"], jack_bias=meta["jack_bias"], mirror=meta["echo_mirror"], copy=meta["echo_copy"], down_jump=meta["down_jump"],
              shape=tuple(meta["echo_shape"]), hold_temp=meta.get("hold_temp", 1.0), hold_fit=meta.get("hold_fit"), hold_model=dict(np.load(f"runs/{meta['hold_model']}.npz")) if meta.get("hold_model") else None)
    todo = []
    for j, ((r, s, c), pat) in enumerate(zip(rc, pats)):
        beat = 4.0 * r["b0"] + np.flatnonzero(((np.maximum(pat, 0)[:, None] >> np.arange(48)) & 1).ravel()) / 12.0
        spb = 60 / c["bpm_max"]; rb, rt = c["beat"], c["t"]; t = np.interp(beat, rb, rt)       # the human chart's own clock (as bars.bar_view)
        t = np.where(beat < rb[0], rt[0] - (rb[0] - beat) * spb, np.where(beat > rb[-1], rt[-1] + (beat - rb[-1]) * spb, t))
        js, hs = style_shares(meta, r["slot"], int(c["meter"]), 0, s["id"])
        todo.append(None if len(t) < 4 else dict(t=t, beat=beat, slot=r["slot"], style=r["style"], nps=len(t) / max(t[-1] - t[0], 1.0), pack=r["pack"],
                    audio=step_audio(np.load(f"data/feat/{s['id']}.npy", mmap_mode="r"), np.round(t * 100).astype(int) + s["lag"]),
                    meter=meter_index(c.get("level", c["meter"])), seed=seed + j, sty=(10 * js, 10 * hs, 1)))
    out = [np.zeros((len(p), 48, 4), np.uint8) for p in pats]; order = sorted((j for j, x in enumerate(todo) if x is not None), key=lambda j: len(todo[j]["t"]))
    for k in range(0, len(order), batch):
        for j, st in zip(order[k:k + batch], write_arrows_many(model, [todo[j] for j in order[k:k + batch]], dev, **kw)):
            out[j] = steps_grid(st, rc[j][0]["b0"], len(pats[j]))
        print(f"  arrows: {min(k + batch, len(order))} of {len(order)} charts", flush=True)
    return out


def make_fakes(split, n, dev, models=("b5", "b3")):
    """Our models' charts for (about n of) a split's charts, whole songs at a time -> data/critic/<split>_fake.pkl
    {row number: {model name: picture, model name + "_pat": its rhythm per bar}}."""
    import torch
    rc = rows_charts(split); songs = list(dict.fromkeys(r["song"] for r, _, _ in rc)); keep = set(songs[:: max(round(len(rc) / max(n, 1)), 1)]) if n < len(rc) else set(songs)
    idx = [i for i, (r, _, _) in enumerate(rc) if r["song"] in keep and np.mean(np.asarray(r["pat"]) >= 0) > 0.9 and len(r["pat"]) >= 8]
    sub = [rc[i] for i in idx]; out = {i: {} for i in idx}; print(split, len(idx), "charts of", len(keep), "songs", flush=True)
    for name in models:
        pats = write_chain(name, [r for r, _, _ in sub], torch.device(dev))
        for i, p, g in zip(idx, pats, write_arrows(sub, pats, torch.device(dev))):
            out[i][name], out[i][name + "_pat"] = g, p
        pickle.dump(out, open(DATA / f"{split}_fake.pkl", "wb"))


def folder_charts(folder):
    """The charts a test run kept (endtoend.py ... keep=true: one folder per song) as the critic sees them: on OUR tempo
    grid, with the song's audio at our positions -> {(song, level): (picture, audio features, first bar, level index, difficulty)}."""
    from preview import chart_json
    from place3 import meter_index
    from generate import intensity
    out = {}; names = ["Beginner", "Easy", "Medium", "Hard", "Challenge"]
    for d in sorted(pathlib.Path(folder).iterdir()):
        sm = next(d.glob("*.sm"), None)
        if sm is None:
            continue
        cj = chart_json(sm); bt = np.array([b[0] for b in cj["beats"]]); nbt = np.arange(len(bt)); sid = json.load(open(d / "info.json"))["title"]
        mel = np.load(f"data/feat/{sid}.npy", mmap_mode="r"); T = len(mel); z = bars.onset_z(mel, T); arc = intensity(mel)
        for c in cj["charts"]:
            steps = {}
            for t, col, _, end in c["notes"]:
                b = round(float(np.interp(t, bt, nbt)) * 48) / 48; st, hl = steps.setdefault(b, ([0] * 4, [0.0] * 4))
                st[col] = 2 if end > t else 1; hl[col] = float(np.interp(end, bt, nbt)) - b if end > t else 0.0
            bs = sorted(steps); b0 = int(np.floor(bs[0] / 4 + 1e-6)); nb = int(np.floor(bs[-1] / 4 + 1e-6)) + 1 - b0
            fr = np.clip(np.round(np.interp(4 * b0 + np.arange(nb * 48) / 12.0, nbt, bt) * 100).astype(int), 0, T - 1); zz = bars.near(z, fr)
            f = np.stack([np.zeros_like(zz), np.clip(zz, -2, 6), zz > 0.5, arc[fr]], 1).reshape(nb, 48, 4).astype(np.float16)
            out[(sid, int(c["meter"]))] = (steps_grid([(b, *steps[b]) for b in bs], b0, nb), f, b0, meter_index(int(c["meter"])), names.index(c["name"]) if c["name"] in names else 2)
    return out


def pipeline(name, folder, dev="cpu"):
    """How often the critic ranks the human chart above ours of the same test song and level (0.5 = cannot tell), for a kept test run."""
    from sklearn.metrics import roc_auc_score
    from place3 import meter_index
    model, ck = load_model(name, dev); ours = folder_charts(folder); rows = pickle.load(open("data/bars48/test.pkl", "rb")); H = pickle.load(open(DATA / "test_human.pkl", "rb"))
    lv = {(sid, m): k for (sid, k), (_, _, _, m, _) in ours.items()}
    A = pickle.load(open(DATA / "test_arc.pkl", "rb"))
    pairs = [((H[i], feats4(r["feats"], A[i]), r["b0"], r["meter"], r["slot"]), ours[(r["song"], lv[(r["song"], r["meter"])])]) for i, r in enumerate(rows) if (r["song"], r["meter"]) in lv]
    h, o = score(model, ck, [a for a, _ in pairs], dev), score(model, ck, [b for _, b in pairs], dev); slot = np.array([a[4] for a, _ in pairs])
    auc = lambda m: float(roc_auc_score(np.r_[np.ones(m.sum()), np.zeros(m.sum())], np.r_[h[m], o[m]]))
    return {"charts": len(pairs), "human ranked above ours": auc(slot >= 0), "Beginner-Easy": auc(slot < 2), "Medium": auc(slot == 2), "Hard-Challenge": auc(slot > 2),
            "human in the pair scores higher": float(np.mean(h > o)), "mean score human": float(h.mean()), "ours": float(o.mean())}


def demo():
    import torch
    g = steps_grid([(4.0, [1, 0, 0, 0], [0, 0, 0, 0]), (5.0, [0, 2, 0, 1], [0, 1.0, 0, 0]), (7.5, [0, 0, 1, 0], [0, 0, 0, 0])], 1, 2)
    assert g.shape == (2, 48, 4) and g[0, 0, 0] == 1 and g[0, 12, 1] == 2 and (g[0, 13:24, 1] == 3).all() and g[0, 24, 1] == 0 and g[0, 12, 3] == 1 and g[0, 42, 2] == 1
    rng = np.random.default_rng(0); big = np.concatenate([np.roll(g, 6 * k, 1) for k in range(8)]); n = int(((big == 1) | (big == 2)).any(-1).sum())
    for k in DAMAGE:
        d = damage(k, big, rng); assert d.shape == big.shape and (d != big).any(), k
    assert int(np.isin(damage("thin", big, rng), (1, 2)).any(-1).sum()) < n and int(((damage("arrows", big, rng) == 1).any(-1)).sum()) == n
    f = np.zeros((16, 48, 4), np.float16); x, ph, real = window(big, f, 1, 4, True); assert x.shape == (W, dim(True)) and real.sum() == 12 and ph[0] == 1
    m = build(dim(True), 32, 1, 2); y = m(torch.from_numpy(x)[None], torch.from_numpy(ph)[None], torch.tensor([3]), torch.tensor([1]), torch.from_numpy(real)[None])
    assert y.shape == (1, W)
    s = score(m.eval(), {"arrows": True}, [(big, f, 1, 3, 1), (big[:5], f[:5], 1, 3, 1)], "cpu"); assert s.shape == (2,)
    print("critic.py self-check passed")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "check":
        demo()
    elif cmd == "grids":
        make_grids()
    elif cmd == "pipeline":                                       # python src/critic.py pipeline <critic> <kept run's folder>
        print(json.dumps(pipeline(sys.argv[2], sys.argv[3]), indent=1))
    elif cmd == "fakes":
        make_fakes(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 1 << 30, sys.argv[4] if len(sys.argv) > 4 else "mps")
    else:
        ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["train", "eval"]); ap.add_argument("--name", required=True)
        ap.add_argument("--rhythm", action="store_true", help="see the rhythm only, not the arrows")
        ap.add_argument("--kinds", default="b5:3,b3:1," + ",".join(k + ":0.5" for k in DAMAGE) + ",other:1"); ap.add_argument("--steps", type=int, default=6000)
        ap.add_argument("--batch", type=int, default=96); ap.add_argument("--lr", type=float, default=3e-4); ap.add_argument("--eval-every", type=int, default=500); ap.add_argument("--device", default="mps")
        a = ap.parse_args()
        if a.cmd == "train":
            train(a)
        else:
            import torch
            model, ck = load_model(a.name, torch.device(a.device))
            print(a.name, "(best at step", ck["step"], ") learned from", ck["kinds"]); print(json.dumps(auc_table(model, ck, "val", torch.device(a.device), tuple(DAMAGE) + ("other", "b5", "b3"), 800), indent=1))
