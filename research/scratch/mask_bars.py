"""All-at-once rhythm: the bar model trained to fill in hidden bars from both sides (a discrete "absorbing" diffusion:
bars are hidden at random, the network guesses them from the audio features and whatever bars are visible), then a whole
chart is decoded in a few passes instead of one bar after another.

  python mask_bars.py train [steps]     -> runs/b4m/best.pt
  python mask_bars.py eval              validation charts: this model at 4 / 8 / 16 passes and one bar per pass, against b3
"""
import sys, math, pickle, time, pathlib
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
sys.path.insert(0, "src")
import bars
from place3 import PACK_INDEX

dev = torch.device("mps"); P, CTX, D = 48, 128, 256
ck3 = torch.load("runs/b3/best.pt", map_location="cpu", weights_only=False); vocab, st = ck3["vocab"], ck3["styles"]
V = len(vocab); tok_of = {int(k): i for i, k in enumerate(vocab)}; MASK, NONE = V, V + 1; EXTRA = P + 3


class Net(nn.Module):
    def __init__(s):
        super().__init__()
        s.feat, s.tok, s.ref, s.refsim = nn.Linear(6 * P + EXTRA, D), nn.Embedding(V + 1, D), nn.Embedding(V + 2, D), nn.Linear(2, D)
        s.pos, s.phase = nn.Embedding(256, D), nn.Embedding(8, D)
        s.slot, s.meter, s.pack, s.fam, s.code = nn.Embedding(6, D), nn.Embedding(26, D), nn.Embedding(len(PACK_INDEX) + 1, D), nn.Embedding(4, D), nn.Embedding(bars.NSTYLE + 1, D)
        s.tf = nn.TransformerEncoder(nn.TransformerEncoderLayer(D, 4, 4 * D, 0.1, "gelu", batch_first=True, norm_first=True), 6)
        s.norm, s.out = nn.LayerNorm(D), nn.Linear(D, V)

    def forward(s, feat, tok, ref, refsim, pos, phase, slot, meter, pack, fam, code, pad):
        x = s.feat(feat) + s.tok(tok) + s.ref(ref) + s.refsim(refsim) + s.pos(pos) + s.phase(phase)
        x = x + (s.slot(slot) + s.meter(meter) + s.pack(pack) + s.fam(fam) + s.code(code)).unsqueeze(1)
        return s.out(s.norm(s.tf(x, src_key_padding_mask=pad)))


def prepare(rows):
    bars.link(rows, P)
    for r in rows:
        r["tok"] = np.array([tok_of.get(int(x), 0) if x >= 0 else 0 for x in r["pat"]], np.int64); r["code"] = bars.style_code(r["pat"], r["slot"], st, P)
        r["twin"], r["alike"] = bars.twin_bars(r["feats"])
        f = r["feats"].astype(np.float32) * np.array([1 / 3, 1 / 2, 1], np.float32); nxt = np.concatenate([f[1:], np.zeros_like(f[:1])])
        r["x"] = np.concatenate([f.reshape(len(f), -1), nxt.reshape(len(f), -1)], 1)


def pack_rows(rows, toks, a0s, drop=None, rng=None):
    """Network inputs for windows of charts. toks: per chart, the tokens as currently known (MASK where hidden)."""
    B = len(rows); L = min(CTX, max(len(r["tok"]) - a for r, a in zip(rows, a0s)))
    feat = np.zeros((B, L, 6 * P + EXTRA), np.float32); tok = np.full((B, L), MASK, np.int64); ref = np.full((B, L), NONE, np.int64); refsim = np.zeros((B, L, 2), np.float32)
    pos = np.zeros((B, L), np.int64); phase = np.zeros((B, L), np.int64); pad = np.ones((B, L), bool); meta = np.zeros((5, B), np.int64)
    for i, (r, t, a) in enumerate(zip(rows, toks, a0s)):
        n = min(len(r["tok"]) - a, L); below = r["below"][a:a + n]
        if drop is not None and drop[i, 0]:
            below = np.zeros_like(below)
        feat[i, :n] = np.concatenate([r["x"][a:a + n], below], 1); tok[i, :n] = t[a:a + n]; pad[i, :n] = False
        tw = r["twin"][a:a + n]; has = tw >= a                    # the alike earlier bar, if it lies inside the window
        ref[i, :n] = np.where(has, t[np.maximum(tw, 0)], NONE); refsim[i, :n] = np.stack([r["alike"][a:a + n] * has, has], 1)
        pos[i, :n] = np.minimum(np.arange(a, a + n), 255); phase[i, :n] = (r["b0"] + np.arange(a, a + n)) % 8
        meta[:, i] = [r["slot"], r["meter"], 0 if (drop is not None and drop[i, 1]) else r["pack"], r["style"], 0 if (drop is not None and drop[i, 2]) else r.get("use_code", r["code"])]
    ten = lambda x: torch.from_numpy(x).to(dev)
    return [ten(feat), ten(tok), ten(ref), ten(refsim), ten(pos), ten(phase)] + [ten(m) for m in meta] + [ten(pad)]


def train(steps):
    tr = pickle.load(open(f"{bars.DATA}/train.pkl", "rb")); va = pickle.load(open(f"{bars.DATA}/val.pkl", "rb")); prepare(tr); prepare(va)
    model = Net().to(dev); rng = np.random.default_rng(0); w = np.array([r["q"] for r in tr]); w = w / w.sum()
    opt = torch.optim.AdamW(model.parameters(), lr=5e-4, weight_decay=0.05); sched = torch.optim.lr_scheduler.OneCycleLR(opt, 5e-4, total_steps=steps, pct_start=0.05)
    def loss_of(rows, g, train_mode):
        a0 = [int(g.integers(0, max(len(r["tok"]) - CTX, 0) + 1)) if train_mode else 0 for r in rows]
        share = g.uniform(0.05, 1.0, len(rows)) if train_mode else np.full(len(rows), 0.5)
        hide = [g.random(len(r["tok"])) < s for r, s in zip(rows, share)]
        toks = [np.where(h, MASK, r["tok"]) for r, h in zip(rows, hide)]
        drop = np.stack([g.random(len(rows)) < 0.3, g.random(len(rows)) < 0.25, g.random(len(rows)) < 0.15], 1) if train_mode else None
        x = pack_rows(rows, toks, a0, drop); L = x[1].shape[1]
        tgt = np.zeros((len(rows), L), np.int64); m = np.zeros((len(rows), L), np.float32)
        for i, (r, h, a) in enumerate(zip(rows, hide, a0)):
            n = min(len(r["tok"]) - a, L); tgt[i, :n] = r["tok"][a:a + n]; m[i, :n] = h[a:a + n]
        tgt, m = torch.from_numpy(tgt).to(dev), torch.from_numpy(m).to(dev)
        ce = F.cross_entropy(model(*x).transpose(1, 2), tgt, reduction="none")
        return (ce * m).sum() / m.sum().clamp(min=1)
    best, run, t0 = 1e9, 0.0, time.time(); out = pathlib.Path("runs/b4m"); out.mkdir(exist_ok=True)
    for step in range(1, steps + 1):
        l = loss_of([tr[i] for i in rng.choice(len(tr), 64, p=w)], rng, True)
        opt.zero_grad(set_to_none=True); l.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0); opt.step(); sched.step()
        run = l.item() if step == 1 else 0.98 * run + 0.02 * l.item()
        if step % 500 == 0 or step == steps:
            model.eval(); g = np.random.default_rng(1)
            with torch.no_grad():
                v = float(np.mean([loss_of(va[i:i + 64], g, False).item() for i in range(0, len(va), 64)]))
            model.train()
            print(f"step {step} train {run:.3f} | validation, half the bars hidden: choices per hidden bar {math.exp(v):.2f} | {(time.time() - t0) / step:.2f} s/step", flush=True)
            if v < best:
                best = v; torch.save({"model": model.state_dict(), "step": step, "val": v}, out / "best.pt")


def decode(model, rows, passes, temp=1.0, seed=0):
    """Whole charts in `passes` network calls: every pass guesses all hidden bars and keeps a random share of the guesses
    (so that after the last pass none is hidden). passes=0: one bar per pass, in random order. Returns rhythms and calls."""
    g = np.random.default_rng(seed); out = [None] * len(rows); calls = 0
    for b in range(0, len(rows), 64):
        rs = rows[b:b + 64]; n = [min(len(r["tok"]), CTX) for r in rs]; toks = [np.full(len(r["tok"]), MASK, np.int64) for r in rs]
        N = passes or max(n)
        for k in range(N):
            x = pack_rows(rs, toks, [0] * len(rs)); calls += 1
            with torch.no_grad():
                lg = model(*x).float().cpu().numpy() / temp
            lg[:, :, 0] = -1e9                                   # never "a rhythm outside the stock"
            for i in range(len(rs)):
                hid = np.flatnonzero(toks[i][:n[i]] == MASK)
                if not len(hid):
                    continue
                left = N - k; take = hid if left == 1 else hid[g.random(len(hid)) < 1.0 / left] if passes else hid[g.integers(len(hid))][None]
                for j in take:
                    e = np.exp(lg[i, j] - lg[i, j].max()); toks[i][j] = g.choice(V, p=e / e.sum())
        for i in range(len(rs)):
            t = toks[i][:n[i]]; t = np.where(t == MASK, 1, t); out[b + i] = np.maximum(vocab, 0)[t]
    return out, calls


def evaluate():
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import GroupKFold
    rows = [r for r in pickle.load(open(f"{bars.DATA}/val.pkl", "rb")) if np.mean(r["pat"] >= 0) > 0.9 and 16 <= len(r["pat"]) <= CTX]; prepare(rows)
    rng = np.random.default_rng(0); song_code = {}
    for r in rows:
        r["use_code"] = song_code.setdefault(r["song"], int(rng.choice(bars.NSTYLE, p=st["share"])) + 1)
    model = Net().to(dev).eval(); ck = torch.load("runs/b4m/best.pt", map_location="cpu", weights_only=False); model.load_state_dict(ck["model"])
    b3, ck_b3 = bars.load_model("b3", dev)
    human = [r["pat"] for r in rows]; slot = np.array([r["slot"] for r in rows]); group = np.array([r["song"] for r in rows]); Dh = np.array([bars.describe(h, 48) for h in human])
    q4 = sum(1 << (12 * k) for k in range(4)); odd = sum(1 << (3 * k) for k in range(1, 16, 2))
    def judge(Dg):
        X = np.concatenate([np.column_stack([Dh, slot]), np.column_stack([Dg, slot])]); y = np.r_[np.zeros(len(Dh)), np.ones(len(Dg))]; g2 = np.r_[group, group]; p = np.zeros(len(y))
        for a, b in GroupKFold(5).split(X, y, g2):
            p[b] = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06, max_leaf_nodes=8, l2_regularization=1.0, random_state=0).fit(X[a], y[a]).predict_proba(X[b])[:, 1]
        return roc_auc_score(y, p)
    def row(label, G, calls, secs):
        Dg = np.array([bars.describe(g, 48) for g in G]); hard = slot >= 3
        agree = np.mean([2 * bars.pop(h[h >= 0] & g[h >= 0]).sum() / max(bars.pop(h[h >= 0]).sum() + bars.pop(g[h >= 0]).sum(), 1) for h, g in zip(human, G)])
        kept = []
        for r, g in zip(rows, G):
            low = ((r["below"][:, :P] > 0.5).astype(np.int64) << np.arange(P)).sum(1)
            if r["below"][:, P].any(): kept.append(bars.pop(g & low).sum() / max(bars.pop(low).sum(), 1))
        six = lambda Gs: np.mean([100 * bars.pop(np.maximum(g, 0) & odd).sum() / max(bars.pop(np.maximum(g, 0)).sum(), 1) for g, s in zip(Gs, slot) if s >= 3])
        print(f"  {label:34s} judge {judge(Dg):.3f} | agree {agree:.3f} | steps per bar {Dg[:, 5].mean():.2f} | bar same as the one before {Dg[:, 0].mean():.3f} | different rhythms per 100 bars {Dg[:, 1].mean():5.1f} | "
              f"4 favourites {Dg[:, 8].mean():5.1f}% | repeats 1/2/4/8 bars back per 100 {Dg[:, 9].mean():5.1f} | hard: 16ths {six(G):4.1f}%, favourites {Dg[hard, 8].mean():4.1f}% | easier chart's steps kept {100 * np.mean(kept):.1f}% | {calls} calls, {secs:.0f} s", flush=True)
    print(f"{len(rows)} validation charts ({len(set(group))} songs), rhythm only, on the human chart's bar lines, shown the human's next easier chart. Masked model from step {ck['step']}.")
    print(f"  {'human charts':34s} judge   -   | agree   -   | steps per bar {Dh[:, 5].mean():.2f} | bar same as the one before {Dh[:, 0].mean():.3f} | different rhythms per 100 bars {Dh[:, 1].mean():5.1f} | 4 favourites {Dh[:, 8].mean():5.1f}% | "
          f"repeats 1/2/4/8 bars back per 100 {Dh[:, 9].mean():5.1f} | hard: 16ths {np.mean([100 * bars.pop(np.maximum(h, 0) & odd).sum() / max(bars.pop(np.maximum(h, 0)).sum(), 1) for h, s in zip(human, slot) if s >= 3]):4.1f}%, favourites {Dh[slot >= 3, 8].mean():4.1f}%")
    t0 = time.time(); G = bars.write_rhythms(b3, ck_b3, [dict(r, code=r["use_code"]) for r in rows], dev, seed=1); row("b3, one bar after another", G, max(len(r["tok"]) for r in rows) * 1, time.time() - t0)
    for passes in (4, 8, 16, 0):
        t0 = time.time(); G, calls = decode(model, rows, passes, seed=1); row(f"all at once, {passes or 'one bar per'} pass{'es' if passes else ''}", G, calls // max(math.ceil(len(rows) / 64), 1), time.time() - t0)
    for temp in (0.8, 1.2):
        t0 = time.time(); G, calls = decode(model, rows, 8, temp=temp, seed=1); row(f"all at once, 8 passes, draw {temp}", G, calls // max(math.ceil(len(rows) / 64), 1), time.time() - t0)


if __name__ == "__main__":
    train(int(sys.argv[2]) if len(sys.argv) > 2 else 3000) if sys.argv[1] == "train" else evaluate()
