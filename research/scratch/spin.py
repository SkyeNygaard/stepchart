"""SPIN on the rhythm writer (NOTEBOOK 11-19, "SPIN"; Chen et al. 2024, "Self-Play Fine-Tuning Converts Weak Language
Models to Strong Language Models"). Start from a trained writer. Each round: for N training charts, the writer writes
its own chart from exactly the inputs of the human chart's training row (the human's easier chart, the level, the
release, the tempo, the density - all told as in training), left to right, drawing every half bar as it would when
generating (Beginner quarter notes, Easy eighths, the rare-rhythm bucket never). Then it is trained, one pass over those
pairs, to make the human chart more likely and its own less likely, each against a frozen copy of the writer as it
was at the start of the round (DPO's loss with "human over ours" as every preference):
    loss = -log sigmoid(beta * [(log p(human) - log p_frozen(human)) - (log p(ours) - log p_frozen(ours))])
where log p(chart) is the sum over its half bars, as the writer scores them in training. The next round starts from
the result. No reward model and no judge.
  python research/scratch/spin.py <from> <to> [rounds=3] [charts=2048] [beta=0.1] [lr=2e-5]   (TRIAL=1: CPU, 8 charts)
-> runs/<to>/best.pt (and writer.npz copied from <from>: same rhythm stock)."""
import sys, os, copy, math, pickle, time, pathlib, shutil
os.environ.setdefault("GRID", "48"); os.environ.setdefault("PYTORCH_MPS_HIGH_WATERMARK_RATIO", "0.7"); os.environ.setdefault("PYTORCH_MPS_LOW_WATERMARK_RATIO", "0.0")
TRIAL = bool(os.environ.get("TRIAL"))
if TRIAL:
    os.environ["DEV"] = "cpu"
sys.path[:0] = ["src", "research/scratch"]
import numpy as np, torch, torch.nn.functional as F
import fill, fine_lib
dev, CTX = fill.dev, fill.CTX


def parts(m, x):
    """(the listening layers' output plus what is told per half bar except the rhythms themselves, a function of the
    rhythm-dependent inputs -> scores): as fill.run for a left-to-right network with the pointers."""
    m.feat.meter = x[7]
    told = (m.slot(x[6]) + m.meter(x[7]) + m.pack(x[8]) + m.fam(x[9]) + m.code(x[10]) + (m.tempo(x[-1 - fill.DENS][:, None]) if fill.TEMPO else 0)
            + (m.dens(x[-1][:, None]) if fill.DENS else 0)).unsqueeze(1)
    return m.enc(m.feat(x[0]) + m.pos(x[4]) + m.phase(x[5]) + told, src_key_padding_mask=x[11])


def scores(m, e, x, upto=None):
    h = e + m.prev(x[1]) + m.ref(x[2]) + m.refsim(x[3]) + fill.like_in(m, x[3]) + (m.more[0](x[12]) if fill.POINT else 0)
    if upto is not None:
        h = h[:, :upto]
    L = h.shape[1]; return m.out(m.norm(m.tf(h, mask=torch.triu(torch.full((L, L), float("-inf"), device=h.device), 1))))


def allowed(r, V):
    """Rhythms this row's difficulty may be written with (writer.write: Beginner quarter notes, Easy eighths; never the
    rare-rhythm bucket, token 0)."""
    vp = torch.from_numpy(fill.vp); P = fill.P
    ok = torch.ones(V, dtype=torch.bool)
    if r["slot"] < 2:
        step = P // 2 if r["slot"] == 0 else P // 4              # 48 positions a half bar: quarters every 24, eighths every 12
        keep = sum(1 << k for k in range(0, P, step)); ok &= (vp & ~keep) == 0
    ok[0] = False; return ok.to(dev)


def write_own(m, rows, g):
    """Each row's chart written by the writer itself, left to right, from the row's own inputs (first window only)."""
    V = fill.V; toks = [np.zeros(len(r["tok"]), np.int64) for r in rows]
    x = fill.pack_rows(rows, toks, [0] * len(rows)); n = [min(len(r["tok"]), CTX) for r in rows]
    ok = torch.stack([allowed(r, V) for r in rows])
    with torch.no_grad():
        e = parts(m, x)
        for j in range(max(n)):
            x = fill.pack_rows(rows, toks, [0] * len(rows))      # (rebuilt: the earlier half bars as now written feed prev, ref and bef)
            s = scores(m, e, x, j + 1)[:, j].float().masked_fill(~ok, float("-inf"))
            pick = torch.argmax(s + torch.from_numpy(g.gumbel(size=s.shape)).float().to(dev), -1).cpu().numpy()
            for i in range(len(rows)):
                if j < n[i]:
                    toks[i][j] = pick[i]
    return [t[:k] for t, k in zip(toks, n)]


def logp(m, rows, toks):
    """Sum over each chart's half bars (first window) of log p(its rhythm), as in training: [B]."""
    x = fill.pack_rows(rows, toks, [0] * len(rows)); lg = scores(m, parts(m, x), x).float()
    tgt = np.zeros(lg.shape[:2], np.int64); live = np.zeros(lg.shape[:2], np.float32)
    for i, t in enumerate(toks):
        k = min(len(t), CTX); tgt[i, :k] = t[:k]; live[i, :k] = 1
    lp = torch.log_softmax(lg, -1).gather(-1, torch.from_numpy(tgt).to(dev)[..., None])[..., 0]
    return (lp * torch.from_numpy(live).to(dev)).sum(1)


def held_out(m, va):
    """The writer's usual held-out fit: equally likely rhythms per half bar (as fill.train reports it), first windows."""
    m.eval(); tot = cnt = 0.0
    with torch.no_grad():
        for i in range(0, len(va), 32):
            rows = va[i:i + 32]; tot -= logp(m, rows, [r["tok"] for r in rows]).sum().item(); cnt += sum(min(len(r["tok"]), CTX) for r in rows)
    return math.exp(tot / cnt)


def main(src, dst, rounds=3, charts=2048, beta=0.1, lr=2e-5):
    if TRIAL:
        fine_lib.use(("val",)); va = pickle.load(open(f"{fill.DATA}/val.pkl", "rb"))[:8]; tr = va; charts, B = 8, 4
    else:
        fine_lib.use(("val", "train", "extra")); tr, va = (pickle.load(open(f"{fill.DATA}/{s}.pkl", "rb")) for s in ("train", "val")); B = 32
        tr = tr + pickle.load(open(f"{fill.DATA}/extra.pkl", "rb"))
    m = fill.load(src).to(dev)                                    # (first: it sets the flags prepare and pack_rows read)
    fill.prepare(tr)
    if va is not tr:
        fill.prepare(va)
    g = np.random.default_rng(0); wt = np.array([r["q"] for r in tr]); wt = wt / wt.sum()
    out = pathlib.Path("runs") / dst; out.mkdir(exist_ok=True)
    print(f"{src}: held out {held_out(m, va):.3f} equally likely rhythms per half bar", flush=True)
    for rd in range(1, rounds + 1):
        t0 = time.time(); ref = copy.deepcopy(m).eval(); m.eval()
        rows = [tr[i] for i in g.choice(len(tr), charts, replace=False, p=wt)]; own = []
        for i in range(0, len(rows), B):
            own += write_own(m, rows[i:i + B], g)
        same = np.mean([np.mean(o == r["tok"][:len(o)]) for o, r in zip(own, rows)])
        print(f"round {rd}: {len(rows)} charts written by the writer ({time.time() - t0:.0f} s); half bars the same as the human's {100 * same:.1f}%", flush=True)
        opt = torch.optim.AdamW(m.parameters(), lr=lr, weight_decay=0.0); m.train(); acc = []; mar = []
        for i in range(0, len(rows), B):
            rb, ob, hb = rows[i:i + B], own[i:i + B], [r["tok"] for r in rows[i:i + B]]
            with torch.no_grad():
                rh, ro = logp(ref, rb, hb), logp(ref, rb, ob)
            d = beta * ((logp(m, rb, hb) - rh) - (logp(m, rb, ob) - ro))
            loss = -F.logsigmoid(d).mean(); opt.zero_grad(set_to_none=True); loss.backward(); torch.nn.utils.clip_grad_norm_(m.parameters(), 1.0); opt.step()
            acc.append((d > 0).float().mean().item()); mar.append(d.mean().item())
        print(f"round {rd}: trained on {len(rows)} pairs ({time.time() - t0:.0f} s); human ranked above ours by the trained writer, last quarter of the "
              f"round: {np.mean(acc[-max(len(acc) // 4, 1):]):.2f}, margin {np.mean(mar[-max(len(mar) // 4, 1):]):.2f} | held out {held_out(m, va):.3f} choices", flush=True)
        torch.save({"model": m.state_dict(), "step": rd, "val": held_out(m, va)}, out / "best.pt")
    shutil.copyfile(f"runs/{src}/writer.npz", out / "writer.npz")


if __name__ == "__main__":
    a = sys.argv[1:]; kw = dict(kv.split("=", 1) for kv in a[2:])
    main(a[0], a[1], int(kw.get("rounds", 3)), int(kw.get("charts", 2048)), float(kw.get("beta", 0.1)), float(kw.get("lr", 2e-5)))
