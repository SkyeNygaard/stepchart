"""The combined model (NOTEBOOK 11-19, "Combined model"; Skye: "Go straight to the combined model"). ONE network writes a
chart's rhythm, its arrows and its freeze lengths. It is the rhythm writer f10d's recipe exactly (research/scratch/fill.py:
LTR POINT TEMPO DENS, 48 positions a half bar, the wider set), with an arrow-and-freeze part trained in the same network
on the same charts, in the same steps:
  - the writer's song-wide listening layers (fill_enc: every half bar has heard every other, been told the level, the
    release, the tempo, the density and seen the easier chart) are handed, for each step, at its own half bar and the
    next one, to an arrow part built like the arrow network a6s (6 -> 4 layers that look back only, over 192 steps, the
    same per-step inputs: gaps to the coming steps, held panels, place in the beat and bar, its own earlier arrows, the
    step's 10-band sound, the arrows of the step "the music last sounded like", the chart's share of jumps and freezes);
  - a freeze-length part that sees everything the freeze network h1 sees (holdlen.inputs: the gaps, the place in the
    beat, the tempo, the level, the two previous freeze lengths), the arrow part's state, and what the listening layers
    made of the freeze's half bar and the four after it - h1 hears nothing.
One loss: the writer's two (as fill.py) + the arrows' surprise + 0.3 x the freeze lengths' surprise (as arrows.py).
Gradients from the arrows reach the listening layers and the hearing; the freeze part reads them without training them
(as a6s's length head did: freezes are 6% of steps).
  python research/scratch/joint.py train <name> [steps=8000]     (TRIAL=1: 64 validation charts, CPU, 3 rounds)
  python research/scratch/joint.py base                          the separate networks on the same held-out steps: a6s
                                                                 (arrows), a6s's own length guess and h1 (freeze lengths)"""
import sys, os, math, pickle, time, pathlib
for k in ("LTR", "POINT", "TEMPO", "DENS", "WIDE"):
    os.environ.setdefault(k, "1")
os.environ.setdefault("GRID", "48"); os.environ.setdefault("PYTORCH_MPS_HIGH_WATERMARK_RATIO", "0.7"); os.environ.setdefault("PYTORCH_MPS_LOW_WATERMARK_RATIO", "0.0")
if os.environ.get("TRIAL"):
    os.environ["DEV"] = "cpu"
sys.path[:0] = ["src", "research/scratch"]
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
import fill, fine_lib, holdlen
from arrows import chart_arrays, timing_features, step_audio, reference_steps, NTOK, NDUR, NF, NAUD, POW3, PERMS, STYLES
from place3 import PACK_INDEX, meter_index
dev, CTX, SMAX, NH = fill.dev, fill.CTX, 192, holdlen.NIN
TRIAL = bool(os.environ.get("TRIAL"))


class ArrowPart(nn.Module):
    def __init__(s, d=256, layers=4, heads=4):
        super().__init__()
        s.feat, s.sub, s.bar, s.prev, s.posn = nn.Linear(NF, d), nn.Embedding(48, d), nn.Embedding(4, d), nn.Embedding(NTOK + 1, d), nn.Embedding(SMAX, d)
        s.ref, s.refsim, s.aud, s.sty = nn.Embedding(NTOK + 1, d), nn.Linear(2, d), nn.Linear(NAUD, d), nn.Linear(3, d)
        s.here, s.next = nn.Linear(256, d), nn.Linear(256, d)                # the listening layers at the step's half bar and the next
        s.tf = nn.TransformerEncoder(nn.TransformerEncoderLayer(d, heads, 4 * d, 0.1, "gelu", batch_first=True, norm_first=True), layers)
        s.norm, s.tok, s.cur = nn.LayerNorm(d), nn.Linear(d, NTOK), nn.Embedding(NTOK, d)
        s.hx, s.ahead = nn.Linear(NH, d), nn.Linear(5 * 256, d)               # freeze lengths: h1's inputs; the listening layers over 5 half bars
        s.dur = nn.Sequential(nn.Dropout(0.3), nn.Linear(d, d), nn.GELU(), nn.Linear(d, 4 * NDUR))

    def forward(s, A, eh, en):
        L = A["f"].shape[1]
        x = (s.feat(A["f"]) + s.sub(A["sub"]) + s.bar(A["bar"]) + s.prev(A["prev"]) + s.posn(torch.arange(L, device=eh.device)) + s.ref(A["ref"]) + s.refsim(A["refsim"])
             + s.aud(A["aud"]) + s.sty(A["sty"])[:, None] + s.here(eh) + s.next(en))
        return s.norm(s.tf(x, mask=torch.triu(torch.full((L, L), float("-inf"), device=x.device), 1)))

    def dur_logits(s, h, tok, hx, ahead):
        return s.dur(h.detach() + s.cur(tok) + s.hx(hx) + s.ahead(ahead.detach())).unflatten(-1, (4, NDUR))


def trunk(m, x):
    """fill.run for a left-to-right network with the pointers (identical), also returning the listening layers' output."""
    m.feat.meter = x[7]
    told = (m.slot(x[6]) + m.meter(x[7]) + m.pack(x[8]) + m.fam(x[9]) + m.code(x[10]) + m.tempo(x[-2][:, None]) + m.dens(x[-1][:, None])).unsqueeze(1)
    e = m.enc(m.feat(x[0]) + m.pos(x[4]) + m.phase(x[5]) + told, src_key_padding_mask=x[11])
    h = e + m.prev(x[1]) + m.ref(x[2]) + m.refsim(x[3]) + fill.like_in(m, x[3]) + m.more[0](x[12]); L = h.shape[1]
    return m.out(m.norm(m.tf(h, mask=torch.triu(torch.full((L, L), float("-inf"), device=h.device), 1)))), e


def prepare_arrows(rows):
    """Per row, its human chart's steps (data/index.pkl: the row's song, difficulty and level) as the arrow part reads them."""
    idx = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}; t0 = time.time(); bad = 0
    for i, r in enumerate(rows):
        s = idx.get(r["song"]); cs = [c for c in s["charts"] if c["slot"] == r["slot"] and int(c["meter"]) == int(r["meter"])] if s else []
        if len(cs) != 1:
            r["A"] = None; bad += 1; continue
        c = cs[0]; a = chart_arrays(c); beat, t = a["beat"], a["t"]
        mel = np.load(f"data/feat/{s['id']}.npy", mmap_mode="r"); aud = step_audio(mel, np.round(t * 100).astype(int) + s["lag"])
        ref, sim = reference_steps(beat, aud); j = np.floor(beat / 2 + 1e-6).astype(np.int64) - int(r["b0"])
        fz = np.flatnonzero((a["state"] == 2).any(1)); hx = np.zeros((len(fz), NH), np.float16); last = []
        for q, k in enumerate(fz):                                   # h1's view of every freeze start (its first freezing panel's; holdlen.rows)
            hx[q] = holdlen.inputs(beat, t, k, c["slot"], meter_index(c.get("level", c["meter"])), STYLES[s["style"]], (a["state"][k] > 0).sum() > 1, last)
            for p in np.flatnonzero(a["state"][k] == 2):
                last.insert(0, (holdlen.DUR_BEATS[a["dur"][k, p]], beat[k]))
        r["A"] = dict(j=j, state=a["state"].astype(np.int8), dur=a["dur"].astype(np.int8), held=a["held"].astype(np.int8), t=t, beat=beat, aud=aud.astype(np.float16),
                      ref=ref, sim=sim.astype(np.float16), fz=fz, hx=hx, sty=np.float32([10 * a["jump_share"], 10 * a["hold_share"], 1]),
                      a6s=(c["slot"], STYLES[s["style"]], math.log(c["nps"]), PACK_INDEX.get(s["pack"], 0), meter_index(c.get("level", c["meter"]))))
        if i % 2000 == 0:
            print(f"  arrows of {i + 1}/{len(rows)} charts ({time.time() - t0:.0f} s)", flush=True)
    print(f"  {bad} of {len(rows)} charts without a single matching human chart: no arrow loss for them", flush=True)


def pack_arrows(rows, a0s, n_hb, g, train):
    """The arrow part's inputs for the windows fill.pack_rows made: per row up to SMAX steps whose half bars lie in the
    window (in training a random stretch of them, otherwise the first), panels mirrored and flipped at random in training."""
    B = len(rows); z = lambda *sh, dt=np.float32, v=0: np.full((B, SMAX) + sh, v, dt)
    f, sub, bar, prev, tok, dur, w, aud, ref, refsim, hx, jr = z(NF), z(dt=np.int64), z(dt=np.int64), z(dt=np.int64, v=NTOK), z(dt=np.int64), z(4, dt=np.int64, v=-1), z(), z(NAUD), z(dt=np.int64, v=NTOK), z(2), z(NH), z(dt=np.int64)
    sty = np.zeros((B, 3), np.float32)
    for i, (r, a0, n) in enumerate(zip(rows, a0s, n_hb)):
        A = r.get("A")
        if A is None:
            continue
        inw = np.flatnonzero((A["j"] >= a0) & (A["j"] < a0 + n))
        if not len(inw):
            continue
        s0 = inw[0] + (int(g.integers(0, max(len(inw) - SMAX, 0) + 1)) if train else 0); sl = slice(s0, min(s0 + SMAX, inw[-1] + 1)); m = sl.stop - sl.start
        perm = PERMS[int(g.integers(4))] if train else PERMS[0]; st = A["state"][:, perm].astype(np.int64); tk = st @ POW3
        fa, sb, br = timing_features(A["t"], A["beat"], A["held"][:, perm].astype(np.float32))
        f[i, :m], sub[i, :m], bar[i, :m] = fa[sl], sb[sl], br[sl]
        prev[i, :m] = np.r_[[NTOK if s0 == 0 else tk[s0 - 1]], tk[sl][:-1]]; tok[i, :m] = tk[sl]; dur[i, :m] = A["dur"][sl][:, perm]; w[i, :m] = 1
        aud[i, :m] = A["aud"][sl]; has = A["ref"][sl] >= 0
        ref[i, :m] = np.where(has, tk[np.maximum(A["ref"][sl], 0)], NTOK); refsim[i, :m] = np.stack([A["sim"][sl] * has, has], 1)
        q = (A["fz"] >= sl.start) & (A["fz"] < sl.stop); hx[i, A["fz"][q] - sl.start] = A["hx"][q]; jr[i, :m] = A["j"][sl] - a0
        sty[i] = 0 if (train and g.random() < 0.2) else A["sty"]
    ten = lambda x: torch.from_numpy(x).to(dev)
    return dict(f=ten(f), sub=ten(sub), bar=ten(bar), prev=ten(prev), tok=ten(tok), dur=ten(dur), w=ten(w), aud=ten(aud), ref=ten(ref), refsim=ten(refsim), hx=ten(hx), jr=ten(jr), sty=ten(sty))


def gather(e, jr, n):
    """The listening layers' output at half bar jr + k for k < n, zeros past the window: [B, S, 256] each."""
    out = []
    for k in range(n):
        q = jr + k; ok = (q < e.shape[1]).float()[..., None]
        out.append(e.gather(1, q.clamp(max=e.shape[1] - 1)[..., None].expand(-1, -1, e.shape[2])) * ok)
    return out


def losses(m, rows, g, train):
    """(rhythm surprise, the second job, rhythm exact, arrow surprise, arrow exact, freeze-length surprise) on a batch."""
    a0 = [int(g.integers(0, max(len(r["tok"]) - CTX, 0) + 1)) if train else 0 for r in rows]
    drop = np.stack([g.random(len(rows)) < 0.3, g.random(len(rows)) < 0.25, g.random(len(rows)) < 0.15], 1) if train else None
    x = fill.pack_rows(rows, [r["tok"] for r in rows], a0, drop); L = x[1].shape[1]
    tgt = np.zeros((len(rows), L), np.int64)
    for i, (r, a) in enumerate(zip(rows, a0)):
        k = min(len(r["tok"]) - a, L); tgt[i, :k] = r["tok"][a:a + k]
    tgt = torch.from_numpy(tgt).to(dev); live = (~x[11]).float()
    lg, e = trunk(m, x); ce = F.cross_entropy(lg.transpose(1, 2), tgt, reduction="none"); known = ((tgt > 0) & ~x[11]).float()
    z = m.feat.steps(m.feat.heard, x[7][:, None].expand_as(tgt))
    job = (F.binary_cross_entropy_with_logits(z, fill.BITS.to(dev)[tgt], reduction="none").sum(-1) * known).sum() / known.sum().clamp(min=1)
    rce = (ce * live).sum() / live.sum(); racc = ((lg.argmax(-1) == tgt).float() * live).sum() / live.sum()
    A = pack_arrows(rows, a0, [min(len(r["tok"]) - a, L) for r, a in zip(rows, a0)], g, train)
    near = gather(e, A["jr"], 5); h = m.arr(A, near[0], near[1]); w = A["w"]; tl = m.arr.tok(h)
    ace = (F.cross_entropy(tl.transpose(1, 2), A["tok"], reduction="none") * w).sum() / w.sum().clamp(min=1)
    aacc = ((tl.argmax(-1) == A["tok"]).float() * w).sum() / w.sum().clamp(min=1)
    dl = m.arr.dur_logits(h, A["tok"], A["hx"], torch.cat(near, -1))
    dce = F.cross_entropy(dl.flatten(0, 2), A["dur"].flatten(), ignore_index=-1, label_smoothing=0.1 if train else 0.0)
    return rce, job, racc, ace, aacc, dce


def data():
    if TRIAL:
        fine_lib.use(("val",)); va = pickle.load(open(f"{fill.DATA}/val.pkl", "rb"))[:64]; tr = va
    else:
        fine_lib.use(("val", "train", "extra")); tr, va = (pickle.load(open(f"{fill.DATA}/{s}.pkl", "rb")) for s in ("train", "val"))
        tr = tr + pickle.load(open(f"{fill.DATA}/extra.pkl", "rb"))
    print(f"{len(tr)} training charts of {len({r['song'] for r in tr})} songs, {len(va)} held out", flush=True)
    fill.prepare(tr); fill.prepare(va); prepare_arrows(va)
    if tr is not va:
        prepare_arrows(tr)
    return tr, va


def evaluate(m, va):
    m.eval(); g = np.random.default_rng(1)
    with torch.no_grad():
        r = np.array([[v.item() for v in losses(m, va[i:i + 32], g, False)] for i in range(0, len(va), 32)])
    m.train(); return r.mean(0)


def train(name, steps):
    tr, va = data()
    torch.manual_seed(0); m = fill.net(); m.arr = ArrowPart().to(dev); rng = np.random.default_rng(0)
    print(f"{sum(p.numel() for p in m.parameters()) / 1e6:.1f}M weights, of them {sum(p.numel() for p in m.arr.parameters()) / 1e6:.1f}M the arrow-and-freeze part", flush=True)
    wt = np.array([r["q"] for r in tr]); wt = wt / wt.sum(); batch = int(os.environ.get("BATCH", 4 if TRIAL else 32))
    opt = torch.optim.AdamW(m.parameters(), lr=5e-4, weight_decay=0.05); sched = torch.optim.lr_scheduler.OneCycleLR(opt, 5e-4, total_steps=steps, pct_start=0.05)
    out = pathlib.Path("runs") / name; out.mkdir(exist_ok=True); best, t0, run = 1e9, time.time(), np.zeros(6)
    for step in range(1, steps + 1):
        rows = [tr[i] for i in rng.choice(len(tr), batch, p=wt)]
        rce, job, racc, ace, aacc, dce = losses(m, rows, rng, True)
        opt.zero_grad(set_to_none=True); (rce + 0.5 * job + ace + 0.3 * dce).backward(); torch.nn.utils.clip_grad_norm_(m.parameters(), 1.0); opt.step(); sched.step()
        v = np.array([x.item() for x in (rce, job, racc, ace, aacc, dce)]); run = v if step == 1 else 0.98 * run + 0.02 * v
        if step % 500 == 0 or step == steps:
            r = evaluate(m, va); tot = r[0] + r[3] + 0.3 * r[5]
            print(f"step {step} train: rhythm {run[0]:.3f} arrows {run[3]:.3f} | held out: rhythm {math.exp(r[0]):.2f} equally likely choices, {100 * r[2]:.1f}% exact; "
                  f"arrows {r[3]:.3f} ({100 * r[4]:.1f}% exact); freeze lengths {r[5]:.3f} | {(time.time() - t0) / step:.2f} s/step", flush=True)
            if tot < best:
                best = tot; torch.save({"model": m.state_dict(), "step": step, "val": r.tolist()}, out / "best.pt")
    ck = torch.load(out / "best.pt", map_location="cpu", weights_only=False)
    print(f"FINAL {name}: best round {ck['step']}: rhythm {math.exp(ck['val'][0]):.2f} choices ({100 * ck['val'][2]:.1f}% exact), arrows {ck['val'][3]:.3f} "
          f"({100 * ck['val'][4]:.1f}% exact), freeze lengths {ck['val'][5]:.3f}", flush=True)


def base():
    """The separate networks on the same held-out steps (the first SMAX steps of each validation chart's first window, no
    mirroring): a6s's arrow surprise and exactness, its own freeze-length guess, and h1 (which the generator uses)."""
    from arrows import load_model
    fine_lib.use(("val",)); va = pickle.load(open(f"{fill.DATA}/val.pkl", "rb"))[:64 if TRIAL else None]
    fill.prepare(va); prepare_arrows(va); a6 = load_model("a6s", "cpu"); W = dict(np.load("runs/h1.npz")); g = np.random.default_rng(1)
    S = np.zeros(7)
    for i in range(0, len(va), 32):
        rows = va[i:i + 32]; A = pack_arrows(rows, [0] * len(rows), [min(len(r["tok"]), CTX) for r in rows], g, False); A = {k: v.cpu() for k, v in A.items()}
        info = [r["A"]["a6s"] if r.get("A") else (0, 0, 0.0, 0, 0) for r in rows]; col = lambda k, dt: torch.tensor([x[k] for x in info], dtype=dt)
        with torch.no_grad():
            h = a6(A["f"], A["sub"], A["bar"], A["prev"], col(0, torch.long), col(1, torch.long), col(2, torch.float32), A["aud"], col(3, torch.long), col(4, torch.long), A["sty"], A["ref"], A["refsim"])
            tl = a6.tok(h); w = A["w"]
            S[0] += (F.cross_entropy(tl.transpose(1, 2), A["tok"], reduction="none") * w).sum().item(); S[1] += ((tl.argmax(-1) == A["tok"]).float() * w).sum().item(); S[2] += w.sum().item()
            dl = a6.dur_logits(h, A["tok"]); d = A["dur"]; ok = d >= 0
            S[3] += F.cross_entropy(dl[ok], d[ok], reduction="sum").item(); S[4] += ok.sum().item()
            hp = [holdlen.chances(W, A["hx"][b, s].numpy().astype(np.float32)) for b, s in zip(*np.nonzero(ok.any(-1).numpy()))]
            dd = [d[b, s][d[b, s] >= 0].numpy() for b, s in zip(*np.nonzero(ok.any(-1).numpy()))]
            S[5] += sum(-np.log(p[y] + 1e-12) for p, ys in zip(hp, dd) for y in ys); S[6] += sum(len(ys) for ys in dd)
    print(f"a6s on {int(S[2])} held-out steps: arrows {S[0] / S[2]:.3f} ({100 * S[1] / S[2]:.1f}% exact); its own freeze-length guess {S[3] / S[4]:.3f}; h1 {S[5] / S[6]:.3f} "
          f"({int(S[4])} freezes)", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "train":
        train(sys.argv[2], 3 if TRIAL else int(sys.argv[3]) if len(sys.argv) > 3 else 8000)
    elif sys.argv[1] == "base":
        base()
