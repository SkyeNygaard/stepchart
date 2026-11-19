"""Arrow-choice model ("which feet, which panels").

Given the times of the steps (from the timing model, snapped to the beat grid) it writes the arrows one step at a time,
each choice seeing everything it has already written plus the rhythm coming up next. Holds are a step that also
carries a length. Panels are Left, Down, Up, Right.

Train:  python src/arrows.py train --name a1
Score:  python src/arrows.py eval --name a1
"""
import argparse, json, math, os, pathlib, pickle, time
os.environ.setdefault("PYTORCH_MPS_HIGH_WATERMARK_RATIO", "0.7")
os.environ.setdefault("PYTORCH_MPS_LOW_WATERMARK_RATIO", "0.0")
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
import holdlen

STYLES = {"ddr_ac": 0, "ddr_cs": 1, "itg": 2, "community": 3}
NTOK, NDUR, LOOK, CTX = 81, 40, 4, 192
NF = 2 * (LOOK + 1) + 4
NAUD = 30
# When writing, the network is shown a window that grows to the CTX steps it was trained on and then begins again from its
# newer half (arrow_steps): a step looks back CTX/2 to CTX steps. Until 2026-11-16 it was the last 96 steps, sliding by
# one - but the network numbers a step by its place in the window, so then every earlier step changed place at every
# step and all 96 had to be read again; with a window that only grows, what the network made of the earlier steps is
# kept (cached). (On validation charts the uncertainty is 1.15 with 64-128 steps of history against 1.11 with 128-192.)
POW3 = np.array([1, 3, 9, 27])
# every token as 4 panel states (0 nothing, 1 tap, 2 hold start)
TOK_PANELS = np.array([[(k // 3 ** p) % 3 for p in range(4)] for k in range(NTOK)])


JUMP = (((TOK_PANELS == 1).sum(1) == 2) & ((TOK_PANELS == 2).sum(1) == 0)).astype(np.float32)   # plain two-panel jumps (two taps)
HOLD = (TOK_PANELS == 2).any(1).astype(np.float32)               # choices that start a hold
# How many other steps may fall inside a hold, per difficulty (Beginner..Challenge, Edit). Measured on 46,563 holds in
# official charts: 79% have none inside, and these are the 99th percentiles. Without this cap the sampler sometimes
# started an 8-beat hold in a dense passage, which leaves a one-footed tap stream to play around it.
HOLD_INSIDE = [0, 2, 3, 4, 4, 4]


def dur_class(beats):
    """Hold length in beats -> class. Quarter-beat steps up to 8 beats, then whole beats up to 16."""
    q = np.maximum(np.round(np.asarray(beats) * 4), 1)
    return np.where(q <= 32, q - 1, 32 + np.clip(np.ceil(q / 4) - 9, 0, 7)).astype(np.int64)


def dur_beats(cls):
    return (cls + 1) / 4 if cls < 32 else float(cls - 32 + 9)


DUR_BEATS = np.array([dur_beats(c) for c in range(NDUR)])


def timing_features(t, beat, held):
    """Per-step inputs that are known before any arrow is chosen: gaps to the previous step and to the next few steps
    (in seconds and in beats), which panels are still being held, position inside the beat and inside the bar."""
    n = len(t)
    dt = np.diff(t, prepend=t[0] - 8.0); db = np.diff(beat, prepend=beat[0] - 16.0)
    ldt = np.log(np.clip(dt, 0.02, 8.0)); ldb = np.log2(np.clip(db, 1 / 48, 16.0))
    pad = lambda x, k, fill: np.concatenate([x[k:], np.full(min(k, n), fill)])[:n]
    f = np.zeros((n, NF), dtype=np.float32)
    for k in range(LOOK + 1):          # k=0: gap before this step; k>=1: gaps before the k-th next step
        f[:, k] = pad(ldt, k, math.log(8.0)); f[:, LOOK + 1 + k] = pad(ldb, k, 4.0)
    f[:, -4:] = held
    sub = (np.round(beat * 48).astype(np.int64) % 48)
    bar = (np.floor(beat + 1e-3).astype(np.int64) % 4)
    return f, sub, bar


def step_audio(mel, frames):
    """What each step sounds like, from the log-mel spectrogram (100 frames/s), in 10 coarse frequency bands:
    level  - loudness in the 40 ms from the step,
    attack - how much louder that is than the 70 ms before it (a drum hit or accent scores high),
    sustain - loudness 60-300 ms later relative to the level (a held note or pad scores high).
    Lets the arrow model put jumps on accents and holds on sustained sounds instead of placing them blindly."""
    band = (np.asarray(mel, dtype=np.float32).reshape(len(mel), 10, 8).mean(2) - 2.1) / 2.0
    cs = np.concatenate([np.zeros((1, 10), np.float32), np.cumsum(band, 0)])
    n = len(band)
    def mean(a, b):                                   # mean of band[f+a : f+b] per step, clipped to the song
        lo, hi = np.clip(frames + a, 0, n - 1), np.clip(frames + b, 1, n)
        hi = np.maximum(hi, lo + 1)
        return (cs[hi] - cs[lo]) / (hi - lo)[:, None]
    level = mean(0, 4)
    return (3 * np.concatenate([level, level - mean(-8, -1), mean(6, 30) - level], 1)).astype(np.float32)


def reference_steps(beat, aud):
    """"The last time the music sounded like this": for every step, the matching step in an earlier bar (4 beats) that has
    exactly the same rhythm, lies at least two bars back and sounds most like this bar; -1 if there is none.
    beat [n] step positions in beats, aud [n, k] what each step sounds like (step_audio). Uses only rhythm and sound, so
    it is known before any arrow is written. Returns (index of the reference step [n], how alike the two bars sound [n], -1..1)."""
    n = len(beat); ref = np.full(n, -1, dtype=np.int64); sim = np.zeros(n, dtype=np.float32)
    if n == 0:
        return ref, sim
    z = (aud - aud.mean(0)) / (aud.std(0) + 1e-6)
    bar = np.floor(np.asarray(beat) / 4 + 1e-6).astype(np.int64); pos = (np.round((np.asarray(beat) % 4) * 48).astype(np.int64) % 192)
    starts = np.flatnonzero(np.diff(bar, prepend=bar[0] - 1))
    seen = {}                                                    # rhythm of a bar -> [(bar number, first step, unit vector of its sound)]
    for a, b in zip(starts, list(starts[1:]) + [n]):
        v = z[a:b].ravel(); v = v / (np.linalg.norm(v) + 1e-9)
        prior = [g for g in seen.get(pos[a:b].tobytes(), []) if g[0] <= bar[a] - 2]
        if prior:
            sims = np.array([v @ g[2] for g in prior]); k = int(sims.argmax())
            ref[a:b] = prior[k][1] + np.arange(b - a); sim[a:b] = sims[k]
        seen.setdefault(pos[a:b].tobytes(), []).append((bar[a], a, v))
    return ref, sim


def chart_arrays(c):
    """Index chart record -> arrays over its steps: token, hold-length class per panel (-1 = no hold), held flags, timing."""
    digits = (c["code"][:, None] // (4 ** np.arange(3, -1, -1))) % 4          # [rows, 4] in L D U R order
    step_rows = np.flatnonzero(c["is_step"])
    state = np.zeros((len(step_rows), 4), dtype=np.int64)
    dur = np.full((len(step_rows), 4), -1, dtype=np.int64)
    end = np.full((len(step_rows), 4), -1e9)
    for p in range(4):
        tails = np.flatnonzero(digits[:, p] == 3)
        for i, r in enumerate(step_rows):
            d = digits[r, p]
            if d == 1:
                state[i, p] = 1
            elif d == 2:
                j = tails[np.searchsorted(tails, r, side="right"):][:1]
                if len(j) and c["beat"][j[0]] > c["beat"][r]:
                    state[i, p] = 2; dur[i, p] = dur_class(c["beat"][j[0]] - c["beat"][r]); end[i, p] = c["beat"][j[0]]
                else:
                    state[i, p] = 1
    beat, t = c["beat"][step_rows].astype(np.float64), c["t"][step_rows].astype(np.float64)
    run = np.maximum.accumulate(end, axis=0)                                   # latest hold end seen so far, per panel
    held = np.zeros_like(state, dtype=np.float32)
    held[1:] = run[:-1] > beat[1:, None] + 1e-6
    return {"state": state, "dur": dur, "held": held, "t": t, "beat": beat,
            "jump_share": float(((state > 0).sum(1) >= 2).mean()), "hold_share": float((state == 2).any(1).mean())}


PERMS = [[0, 1, 2, 3], [3, 1, 2, 0], [0, 2, 1, 3], [3, 2, 1, 0]]      # identity, mirror L/R, flip U/D, both


class Arrows(nn.Module):
    def __init__(self, d=256, layers=6, heads=4, use_audio=True, n_packs=0, use_ref=False):
        super().__init__()
        self.use_audio, self.n_packs, self.use_ref = use_audio, n_packs, use_ref
        if use_ref:                                          # a4: sees the arrows it wrote the last time the music sounded like this
            self.ref, self.refsim = nn.Embedding(NTOK + 1, d), nn.Linear(2, d)        # (reference_steps); NTOK = no such moment
        if n_packs:                                          # a3: can be told whose style and which level number (0 = not told),
            self.pack, self.meter = nn.Embedding(n_packs + 1, d), nn.Embedding(26, d)
            self.sty = nn.Linear(3, d)                       # and how jump- and hold-heavy the chart is: [jumps x10, holds x10, told]
        self.aud = nn.Linear(NAUD, d)
        self.feat = nn.Linear(NF, d)
        self.sub, self.bar = nn.Embedding(48, d), nn.Embedding(4, d)
        self.slot, self.style, self.nps = nn.Embedding(6, d), nn.Embedding(4, d), nn.Linear(1, d)
        self.prev = nn.Embedding(NTOK + 1, d)                # +1: "start of chart"
        self.posn = nn.Embedding(CTX, d)
        self.tf = nn.TransformerEncoder(nn.TransformerEncoderLayer(d, heads, 4 * d, 0.1, "gelu", batch_first=True, norm_first=True), layers)
        self.norm = nn.LayerNorm(d)
        self.tok = nn.Linear(d, NTOK)
        self.cur = nn.Embedding(NTOK, d)
        self.dur = nn.Sequential(nn.Dropout(0.3 if n_packs else 0.0), nn.Linear(d, d), nn.GELU(), nn.Linear(d, 4 * NDUR))

    def forward(self, f, sub, bar, prev, slot, style, lognps, aud=None, pack=None, meter=None, sty=None, ref=None, refsim=None):
        L = f.shape[1]
        x = self.feat(f) + self.sub(sub) + self.bar(bar) + self.prev(prev) + self.posn(torch.arange(L, device=f.device))
        if self.use_ref:
            x = x + self.ref(ref) + self.refsim(refsim)
        if self.use_audio:
            x = x + self.aud(aud)
        x = x + (self.slot(slot) + self.style(style) + self.nps(lognps.unsqueeze(-1))).unsqueeze(1)
        if self.n_packs:
            x = x + (self.pack(pack) + self.meter(meter) + self.sty(sty)).unsqueeze(1)
        mask = torch.triu(torch.full((L, L), float("-inf"), device=f.device), 1)
        return self.norm(self.tf(x, mask=mask))

    def dur_logits(self, h, tok):
        # a3: read the shared layers without training them (holds are rare; letting this head pull on them over-fitted)
        return self.dur((h.detach() if self.n_packs else h) + self.cur(tok)).unflatten(-1, (4, NDUR))


class ArrowPart(nn.Module):
    """The combined model's arrow-and-freeze part (NOTEBOOK 11-19, "Combined model j1"; trained inside the rhythm writer by
    research/scratch/joint.py, its weights the writer's "arr."). a6s's per-step inputs, without what the writer's
    listening layers already carry (difficulty, level, release, family, density), plus those layers' output at the step's
    half bar (eh) and the next (en). Freeze lengths: h1's inputs (holdlen.inputs), this part's state and the listening
    layers over the freeze's half bar and the four after it (ahead)."""
    SEQ = ("f", "sub", "bar", "prev", "aud", "ref", "refsim", "eh", "en")

    def __init__(s, d=256, layers=4, heads=4):
        super().__init__()
        s.feat, s.sub, s.bar, s.prev, s.posn = nn.Linear(NF, d), nn.Embedding(48, d), nn.Embedding(4, d), nn.Embedding(NTOK + 1, d), nn.Embedding(CTX, d)
        s.ref, s.refsim, s.aud, s.sty = nn.Embedding(NTOK + 1, d), nn.Linear(2, d), nn.Linear(NAUD, d), nn.Linear(3, d)
        s.here, s.next = nn.Linear(256, d), nn.Linear(256, d)
        s.tf = nn.TransformerEncoder(nn.TransformerEncoderLayer(d, heads, 4 * d, 0.1, "gelu", batch_first=True, norm_first=True), layers)
        s.norm, s.tok, s.cur = nn.LayerNorm(d), nn.Linear(d, NTOK), nn.Embedding(NTOK, d)
        s.hx, s.ahead = nn.Linear(holdlen.NIN, d), nn.Linear(5 * 256, d)
        s.dur = nn.Sequential(nn.Dropout(0.3), nn.Linear(d, d), nn.GELU(), nn.Linear(d, 4 * NDUR))

    def embed(s, A, lo=0):
        L = A["f"].shape[1]
        return (s.feat(A["f"]) + s.sub(A["sub"]) + s.bar(A["bar"]) + s.prev(A["prev"]) + s.posn(torch.arange(lo, lo + L, device=A["f"].device)) + s.ref(A["ref"])
                + s.refsim(A["refsim"]) + s.aud(A["aud"]) + s.sty(A["sty"])[:, None] + s.here(A["eh"]) + s.next(A["en"]))

    def forward(s, A):
        x = s.embed(A); L = x.shape[1]
        return s.norm(s.tf(x, mask=torch.triu(torch.full((L, L), float("-inf"), device=x.device), 1)))

    def dur_logits(s, h, tok, hx, ahead):
        return s.dur(h.detach() + s.cur(tok) + s.hx(hx) + s.ahead(ahead.detach())).unflatten(-1, (4, NDUR))


def cached_joint(part):
    """As cached(), for the combined model's arrow part: run(x) -> [tok, h] for the newest step, and dur(x) -> its freeze
    lengths' scores [B, 4, NDUR] (the "jdur" request of arrow_steps)."""
    from nets import unread, step_through
    st, kv = {}, [None] * len(part.tf.layers)

    def run(x):
        lo, n = unread(st, x, ArrowPart.SEQ)
        if not n:
            kv[:] = [None] * len(kv)
        t = {k: torch.from_numpy(np.ascontiguousarray(x[k][:, lo:] if k in ArrowPart.SEQ else x[k])) for k in ArrowPart.SEQ + ("sty",)}
        with torch.no_grad():
            h = part.norm(step_through(part.tf.layers, part.embed(t, lo), kv, n)[:, -1])
            return [part.tok(h).float().numpy(), h.float().numpy()]

    def dur(x):
        with torch.no_grad():
            return [part.dur_logits(*(torch.from_numpy(np.ascontiguousarray(x[k])) for k in ("h", "tok", "hx", "ahead"))).float().numpy()]
    return run, dur


# ---------------------------------------------------------------- data
class Charts(torch.utils.data.Dataset):
    def __init__(self, split, n=None, augment=True):
        from place import usable
        idx = pickle.load(open("data/index.pkl", "rb"))
        from place3 import PACK_INDEX, meter_index
        self.items = [(dict(chart_arrays(c), song=s["id"], lag=s["lag"], pack=PACK_INDEX.get(s["pack"], 0), meter=meter_index(c.get("level", c["meter"])), q=s.get("q", 1.0)),
                       c["slot"], STYLES[s["style"]], math.log(c["nps"]))
                      for s in idx if s["split"] == split and usable(s) and s.get("q", 1.0) > 0 for c in s["charts"]]
        w = np.array([it[0]["q"] for it in self.items])          # better-made charts are drawn more often (src/quality.py)
        self.p, self.n, self.augment = w / w.sum(), n or len(self.items), augment

    def __len__(self):
        return self.n

    def __getitem__(self, i):
        rng = np.random.default_rng() if self.augment else np.random.default_rng(i)
        a, slot, style, lognps = self.items[rng.choice(len(self.items), p=self.p) if self.augment else i % len(self.items)]
        n = len(a["t"])
        s0 = int(rng.integers(0, max(n - CTX, 0) + 1))
        sl = slice(s0, s0 + CTX)
        perm = PERMS[rng.integers(4)] if self.augment else PERMS[0]
        f, sub, bar = timing_features(a["t"], a["beat"], a["held"][:, perm])      # whole chart first, then crop:
        f, sub, bar = f[sl], sub[sl], bar[sl]                                      # gaps and look-ahead stay the real ones
        tok_all = a["state"][:, perm] @ POW3
        tok, dur = tok_all[sl], a["dur"][sl][:, perm]
        m = len(tok)
        pad = lambda x, v=0: np.concatenate([x, np.full((CTX - m,) + x.shape[1:], v, dtype=x.dtype)])
        prev = np.concatenate([[NTOK if s0 == 0 else tok_all[s0 - 1]], tok[:-1]])
        w = np.zeros(CTX, dtype=np.float32); w[:m] = 1
        mel = np.load(f"data/feat/{a['song']}.npy", mmap_mode="r")
        aud_all = step_audio(mel, np.round(a["t"] * 100).astype(int) + a["lag"])
        if "ref" not in a:                                      # worked out once per chart (kept by each loader process)
            a["ref"], a["sim"] = reference_steps(a["beat"], aud_all)
        aud = aud_all[sl]
        has = a["ref"][sl] >= 0
        ref = np.where(has, tok_all[np.maximum(a["ref"][sl], 0)], NTOK)
        refsim = np.stack([a["sim"][sl] * has, has], 1).astype(np.float32)
        told = 0 if (self.augment and rng.random() < 0.25) else 1          # a quarter of the time: pack and level not given
        sty = np.zeros(3, np.float32) if (self.augment and rng.random() < 0.2) else np.float32([10 * a["jump_share"], 10 * a["hold_share"], 1])
        return (pad(f), pad(sub), pad(bar), pad(prev), np.int64(slot), np.int64(style), np.float32(lognps), pad(tok), pad(dur, -1), w, pad(aud),
                np.int64(a["pack"] * told), np.int64(a["meter"] * told), sty, pad(ref, NTOK), pad(refsim))


def losses(model, batch):
    f, sub, bar, prev, slot, style, lognps, tok, dur, w, aud, pack, meter, sty, ref, refsim = batch
    h = model(f, sub, bar, prev, slot, style, lognps, aud, pack, meter, sty, ref, refsim)
    ce = F.cross_entropy(model.tok(h).transpose(1, 2), tok, reduction="none")
    tok_loss = (ce * w).sum() / w.sum()
    # label smoothing on hold lengths only while training: holds are rare (6% of steps) and this head over-fitted without it
    dl = F.cross_entropy(model.dur_logits(h, tok).flatten(0, 2), dur.flatten(), ignore_index=-1, label_smoothing=0.1 if model.training else 0.0)
    acc = ((model.tok(h).argmax(-1) == tok).float() * w).sum() / w.sum()
    return tok_loss, dl, acc


def train(a):
    dev = torch.device("mps")
    out = pathlib.Path("runs") / a.name; out.mkdir(parents=True, exist_ok=True)
    from place3 import PACK_INDEX
    from packs import ORDER
    model = Arrows(a.d, a.layers, a.heads, use_audio=not a.no_audio, n_packs=len(PACK_INDEX), use_ref=True).to(dev)
    print(f"{sum(p.numel() for p in model.parameters()) / 1e6:.1f}M parameters", flush=True)
    dl = torch.utils.data.DataLoader(Charts("train", a.steps * a.batch), batch_size=a.batch, num_workers=4, drop_last=True)
    vl = torch.utils.data.DataLoader(Charts("val", augment=False), batch_size=128)
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=0.05)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, a.lr, total_steps=a.steps, pct_start=0.05)
    best, t0, run = 1e9, time.time(), 0.0
    log = open(out / "log.jsonl", "a")
    for step, batch in enumerate(dl, 1):
        tl, dlss, _ = losses(model, [x.to(dev) for x in batch])
        opt.zero_grad(set_to_none=True); (tl + 0.3 * dlss).backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step(); sched.step()
        run = tl.item() if step == 1 else 0.98 * run + 0.02 * tl.item()
        if step % 200 == 0:
            print(f"step {step} arrow loss {run:.4f} {(time.time() - t0) / step:.2f}s/step", flush=True)
        if step % a.eval_every == 0 or step == a.steps:
            model.eval()
            with torch.no_grad():
                r = np.mean([[x.item() for x in losses(model, [x.to(dev) for x in b])] for b in vl], 0)
            model.train()
            log.write(json.dumps({"step": step, "train": run, "val_arrow_nats": r[0], "val_hold_nats": r[1], "val_acc": r[2]}) + "\n"); log.flush()
            print(f"== step {step} val arrow loss {r[0]:.4f} hold-length loss {r[1]:.4f} accuracy {r[2]:.3f}", flush=True)
            ck = {"model": model.state_dict(), "step": step, "val": r.tolist(), "use_audio": not a.no_audio, "n_packs": model.n_packs, "packs": list(ORDER), "use_ref": True, "size": [a.d, a.layers, a.heads]}
            torch.save(ck, out / "last.pt")
            if r[0] < best:
                best = r[0]
                torch.save(ck, out / "best.pt")


def load_model(name, dev):
    ck = torch.load(f"runs/{name}/best.pt", map_location="cpu")
    if ck.get("packs"):
        from packs import ORDER
        assert ck["packs"] == ORDER[:len(ck["packs"])], "src/packs.py ORDER changed under this model: its pack numbers no longer match"
    model = Arrows(*ck.get("size", (256, 6, 4)), use_audio=ck.get("use_audio", False), n_packs=ck.get("n_packs", 0), use_ref=ck.get("use_ref", False)).to(dev).eval()
    model.load_state_dict(ck["model"], strict=False)       # older checkpoints have no audio layer; it is unused for them
    return model


def cached(model):
    """run(x) -> [tok, h] for the newest step, as nets.torch_runner gives them for an "arrows" request - but only the steps
    not read yet go through the network (nets.unread: arrow_steps' window only grows between restarts, so that is one
    step at a time, and the whole window once per CTX/2 steps and when a chart of the batch ends). Give it a model on
    the CPU: the calls are too small for a GPU to pay."""
    from nets import unread, step_through, ARROWS_SEQ, ARROWS_IN
    st, kv = {}, [None] * len(model.tf.layers)

    def run(x):
        lo, n = unread(st, x, ARROWS_SEQ)
        if not n:
            kv[:] = [None] * len(kv)
        t = {k: torch.from_numpy(np.ascontiguousarray(x[k][:, lo:] if k in ARROWS_SEQ else x[k])) for k in ARROWS_IN}
        with torch.no_grad():
            h = model.feat(t["f"]) + model.sub(t["sub"]) + model.bar(t["bar"]) + model.prev(t["prev"]) + model.posn(torch.arange(lo, lo + t["f"].shape[1]))
            if model.use_ref:
                h = h + model.ref(t["ref"]) + model.refsim(t["refsim"])
            if model.use_audio:
                h = h + model.aud(t["aud"])
            h = h + (model.slot(t["slot"]) + model.style(t["style"]) + model.nps(t["lognps"].unsqueeze(-1))).unsqueeze(1)
            if model.n_packs:
                h = h + (model.pack(t["pack"]) + model.meter(t["meter"]) + model.sty(t["sty"])).unsqueeze(1)
            h = model.norm(step_through(model.tf.layers, h, kv, n)[:, -1])
            return [model.tok(h).float().numpy(), h.float().numpy()]
    return run


def echo_plan(beat, rng, mirror=0.0, far=None, shape=0.0):
    """Decide bar by bar, before any arrow is written, which bars will echo an earlier one. For a bar (4 beats) with at
    least 3 steps one draw decides:
      - with chance `mirror` it becomes the left-right mirror image of the nearest bar 1, 2, 4 or 8 bars back that has
        exactly its rhythm (human charts: 14-18% of such bars; the arrow model, choosing step by step: 5-12%);
      - otherwise, if the music has been here before - far = reference_steps(...): the most alike-sounding earlier bar
        with this rhythm, likeness at least 0.7 - with chance `mirror` it mirrors that bar (exact copies were tried and
        overshot: 8.2% of such bars against 6.6% in human charts);
      - otherwise, with chance `shape`, it takes over only the shape of that nearest same-rhythm bar: a jump where that
        bar has a jump, a freeze where it has a freeze, the panels free (human hard charts: 68% of such bars; ours 46%).
    Returns (for every step the earlier step it echoes, or -1; 1 = mirror it, 3 = same shape, 0 = free)."""
    n = len(beat); target = np.full(n, -1, dtype=np.int64); mode = np.zeros(n, dtype=np.int64)
    if n == 0 or mirror + shape <= 0:
        return target, mode
    pos = np.round(np.asarray(beat) * 48).astype(np.int64); bar = pos // 192
    starts = np.flatnonzero(np.diff(bar, prepend=bar[0] - 1)); span = {}
    for a, b in zip(starts, list(starts[1:]) + [n]):
        span[int(bar[a])] = (a, b)
        if b - a < 3:
            continue
        near = next((o for o in (span.get(int(bar[a]) - back) for back in (1, 2, 4, 8))
                     if o and o[1] - o[0] == b - a and (pos[o[0]:o[1]] % 192 == pos[a:b] % 192).all()), None)
        u = rng.random()
        if near and u < mirror:
            target[a:b] = near[0] + np.arange(b - a); mode[a:b] = 1
        elif far is not None and far[0][a] >= 0 and far[1][a] >= 0.7 and mirror <= u < 2 * mirror:
            target[a:b] = far[0][a:b]; mode[a:b] = 1
        elif near and u >= 1 - shape:
            target[a:b] = near[0] + np.arange(b - a); mode[a:b] = 3
    return target, mode


ECHO = 4.0            # how hard an echoing bar is pulled towards its target arrows (added to that choice's score)


def write_arrows_many(model, charts, dev, **kw):
    """arrow_steps with the PyTorch arrow model on this computer."""
    from nets import drive, torch_runner
    return drive(arrow_steps(charts, **kw), torch_runner(dev, arrow=model))


def arrow_steps(charts, temperature=1.0, max_feet=2, jump_bias=0.0, hold_bias=0.0, mirror=0.0, down_jump=0.0, shape=(0.0, 0.0), hold_model=None, look=CTX, inside=None, joint=False):
    """Generator (nets.drive): write arrows for several charts of one song at once (one network pass per step position
    instead of per chart).
    charts: list of dicts with t, beat (arrays over the chart's steps), slot, style, nps, and optionally audio
    (step_audio(...), needed by models trained with it), pack, meter, seed, and sty = (jump share x10, hold share x10, 1):
    how jump- and hold-heavy the chart should be. Told that, the model no longer has to guess the chart's character
    from its own first few arrows, which is what let some samples run away into 40% jumps.
    Returns, per chart, a list of (beat, panel states[4], hold lengths in beats[4]).
    jump_bias: added to the score of every plain jump (two taps); negative when a run-away chart is written again
    (generate.arrow_charts). (A small positive value was used as a standing nudge until 2026-11-17: three seeds showed
    the first-beat jump alone lands nearer the human rate.)
    hold_bias: added to the score of every choice that starts a hold (negative = fewer holds).
    hold_model: the freeze-length network's weights (src/holdlen.py). Given, every freeze length comes from it; without
    it the arrow model's own length guess is drawn plainly (it ends a freeze exactly on the next step 25% of the time,
    human charts 51%; two patches on that guess were each recognised by a critic and are gone).
    mirror: chance that a bar repeating a recent bar's rhythm mirrors that bar's arrows (echo_plan).
    down_jump: added to the score of a plain jump on the first beat of a bar, Hard and Challenge only (human hard charts
    open 15% of bars with one). shape: echo_plan's chance of repeating a bar's jumps and freezes, as (Beginner to Medium,
    Hard and Challenge).
    Hard rules applied while sampling: never step on a panel that is still held or being released; never need more than
    two feet; a hold ends early enough that no more than HOLD_INSIDE[difficulty] other steps fall inside it.
    Random choices come from numpy (seeded per chart), so a seed writes the same chart here and in the browser."""
    C = len(charts)
    n = [len(c["t"]) for c in charts]
    rngs = [np.random.default_rng(c.get("seed", 0)) for c in charts]
    aud = [c["audio"] if c.get("audio") is not None else np.zeros((k, NAUD), np.float32) for c, k in zip(charts, n)]
    base = [timing_features(c["t"], c["beat"], np.zeros((len(c["t"]), 4), np.float32)) for c in charts]   # held panels filled in as we go
    state = [np.zeros((k, 4), dtype=np.int64) for k in n]
    hold_len = [np.zeros((k, 4)) for k in n]
    held = [np.zeros((k, 4), dtype=np.float32) for k in n]
    ends = [np.full(4, -1e9) for _ in charts]
    lasts = [[] for _ in charts]                                # each chart's freezes so far, newest first: (length, start beat)
    feet = (TOK_PANELS > 0).sum(1)
    refs = [reference_steps(c["beat"], a) for c, a in zip(charts, aud)]
    refs = [(np.full_like(r[0], -1), r[1]) if c.get("no_ref") or c.get("audio") is None else r for r, c in zip(refs, charts)]    # no_ref: test what the model does without it
    echo = [echo_plan(c["beat"], np.random.default_rng(np.r_[np.atleast_1d(c.get("seed", 0)), 1]), mirror, far=r, shape=shape[c["slot"] >= 3]) for c, r in zip(charts, refs)]
    softmax = lambda x: (lambda e: e / e.sum())(np.exp(x - x.max()))
    def ref_inputs(j, a, i):                                    # arrows written at each step's reference step, and how alike the bars sound
        r, sm = refs[j][0][a:i + 1], refs[j][1][a:i + 1]
        tk = np.where(r >= 0, state[j][np.maximum(r, 0)] @ POW3, 0)
        has = tk > 0                                            # a reference step that was left out counts as none
        return np.where(has, tk, NTOK).astype(np.int64), np.stack([sm * has, has], 1).astype(np.float32)
    for i in range(max(n, default=0)):
        act = [j for j in range(C) if n[j] > i]
        a = max(0, (i // (look // 2) - 1) * (look // 2))        # the window's start moves only every look/2 steps (see the top of this file; look: "arrows_look", 11-17)
        f, sub, bar, prev = [], [], [], []
        for j in act:
            held[j][i] = ends[j] > charts[j]["beat"][i] + 1e-6
            fj = base[j][0][a:i + 1].copy(); fj[:, -4:] = held[j][a:i + 1]
            f.append(fj); sub.append(base[j][1][a:i + 1]); bar.append(base[j][2][a:i + 1])
            prev.append(np.concatenate([[NTOK if a == 0 else state[j][a - 1] @ POW3], state[j][a:i] @ POW3]).astype(np.int64))
        each = lambda key, dflt, dt: np.array([charts[j].get(key, dflt) for j in act], dt)
        ri = [ref_inputs(j, a, i) for j in act]
        x = dict(f=np.stack(f), sub=np.stack(sub), bar=np.stack(bar), prev=np.stack(prev), slot=each("slot", 0, np.int64),
                 style=each("style", 0, np.int64), lognps=np.log(each("nps", 1.0, np.float32)), aud=np.stack([aud[j][a:i + 1] for j in act]),
                 pack=each("pack", 0, np.int64), meter=each("meter", 0, np.int64),
                 sty=np.array([list(charts[j].get("sty") or (0, 0, 0)) for j in act], np.float32),
                 ref=np.stack([r[0] for r in ri]), refsim=np.stack([r[1] for r in ri]))
        if joint:                                                   # the combined model: its listening layers at each step's half bar and the next
            x["eh"], x["en"] = (np.stack([charts[j]["near"][a:i + 1, k] for j in act]) for k in (0, 1))
        tok, h = yield "arrows", x
        logits = tok / temperature + jump_bias * JUMP + hold_bias * HOLD
        picked = {}
        for r, j in enumerate(act):
            busy = ends[j] > charts[j]["beat"][i] - 1e-6        # held now, or being released at this very step (that foot is not
            ok = (feet >= 1) & ~(TOK_PANELS[:, busy] > 0).any(1) & (feet + int(busy.sum()) <= max_feet)   # free, and the end marker sits in this cell)
            if not ok.any():                                    # both feet are busy holding: leave this step out
                continue
            lg = logits[r].astype(np.float64); lg[~ok] = -np.inf
            if down_jump and charts[j]["slot"] >= 3 and charts[j]["beat"][i] % 4 < 1e-6:
                lg += down_jump * JUMP
            if echo[j][1][i] == 3 and state[j][echo[j][0][i]].any():   # ... or only towards its shape: as many panels, a freeze or not
                was = state[j][echo[j][0][i]]
                lg[(feet == (was > 0).sum()) & ((HOLD > 0) == bool((was == 2).any()))] += ECHO
            elif echo[j][1][i] and state[j][echo[j][0][i]].any():  # this bar echoes an earlier one: pull towards its arrows
                want = state[j][echo[j][0][i]][[3, 1, 2, 0]]      # (left and right swapped: its mirror image)
                lg[int(want @ POW3)] += ECHO                    # (a choice the hard rules forbid stays forbidden: -inf + 4)
            k = int(rngs[j].choice(NTOK, p=softmax(lg)))
            state[j][i] = TOK_PANELS[k]
            if (state[j][i] == 2).any():
                picked[r] = (j, k)
        if picked:
            rows = list(picked); tk = np.array([picked[r][1] for r in rows], np.int64)
            if joint:                                             # the combined model's freeze part: h1's view (its first freezing panel's), its state, what it heard ahead
                hx = np.stack([holdlen.inputs(charts[j]["beat"], charts[j]["t"], i, charts[j]["slot"], charts[j].get("meter", 0), charts[j]["style"], (state[j][i] > 0).sum() > 1, lasts[j])
                               for j, _ in (picked[r] for r in rows)])
                dl = (yield "jdur", {"h": h[rows], "tok": tk, "hx": hx, "ahead": np.stack([charts[picked[r][0]]["near"][i].reshape(-1) for r in rows])})[0]
            else:
                dl = None if hold_model is not None else (yield "dur", {"h": h[rows], "tok": tk})[0] / temperature
            for q, r in enumerate(rows):
                j = picked[r][0]
                bj = charts[j]["beat"]
                cap = HOLD_INSIDE[charts[j]["slot"]] if inside is None else inside      # inside: 11-19 rule test (no cap)
                room = bj[i + 1 + cap] - bj[i] if i + 1 + cap < n[j] else 1e9
                for p in np.flatnonzero(state[j][i] == 2):       # sampled length, cut back to the cap on steps inside a hold
                    if joint:                                     # lengths over the cap ruled out, as for h1
                        z = dl[q, p].astype(np.float64); z[DUR_BEATS > room + 1e-3] = -1e9
                        if z.max() < -1e8:
                            z[0] = 0
                        pr = softmax(z)
                    elif hold_model is not None:                  # lengths over the cap are ruled out, not cut back to it
                        pr = holdlen.chances(hold_model, holdlen.inputs(bj, charts[j]["t"], i, charts[j]["slot"], charts[j].get("meter", 0), charts[j]["style"], (state[j][i] > 0).sum() > 1, lasts[j]), room)
                    else:
                        pr = softmax(dl[q, p].astype(np.float64))
                    hold_len[j][i, p] = min(dur_beats(int(rngs[j].choice(NDUR, p=pr))), room)
                    lasts[j].insert(0, (hold_len[j][i, p], bj[i]))
                    ends[j][p] = bj[i] + hold_len[j][i, p]
    return [[(float(charts[j]["beat"][i]), state[j][i].tolist(), hold_len[j][i].tolist()) for i in range(n[j]) if state[j][i].any()] for j in range(C)]


def evaluate(a):
    """Test-set score, next to two reference points: guessing by overall frequency, and guessing by frequency given
    the previous step (the simplest 'pattern' model)."""
    dev = torch.device("mps")
    model = load_model(a.name, dev)
    tr, te = Charts("train", augment=False), Charts(a.split, augment=False)
    uni = np.ones(NTOK); bi = np.ones((NTOK + 1, NTOK))
    for arr, *_ in tr.items:
        for perm in PERMS:
            tok = arr["state"][:, perm] @ POW3
            np.add.at(uni, tok, 1); np.add.at(bi, (np.concatenate([[NTOK], tok[:-1]]), tok), 1)
    uni /= uni.sum(); bi /= bi.sum(1, keepdims=True)
    nll_u = nll_b = n = 0
    for arr, *_ in te.items:
        tok = arr["state"] @ POW3
        nll_u -= np.log(uni[tok]).sum(); nll_b -= np.log(bi[np.concatenate([[NTOK], tok[:-1]]), tok]).sum(); n += len(tok)
    with torch.no_grad():
        r = np.mean([[x.item() for x in losses(model, [x.to(dev) for x in b])] for b in torch.utils.data.DataLoader(te, batch_size=128)], 0)
    res = {"charts": len(te.items), "steps": n, "perplexity_frequency_only": math.exp(nll_u / n), "perplexity_previous_step": math.exp(nll_b / n),
           "perplexity_model": math.exp(r[0]), "model_top1_accuracy": float(r[2]), "hold_length_perplexity": math.exp(r[1])}
    # habits: write arrows for the human step times of 150 test charts and compare with what the humans wrote
    rng = np.random.default_rng(0)
    pick = [te.items[i] for i in rng.permutation(len(te.items))[:150]]
    human = [habits(arr["state"]) for arr, *_ in pick]
    ours = []
    for j, (arr, slot, style, lognps) in enumerate(pick):
        aud = step_audio(np.load(f"data/feat/{arr['song']}.npy", mmap_mode="r"), np.round(arr["t"] * 100).astype(int) + arr["lag"])
        out = write_arrows_many(model, [dict(t=arr["t"], beat=arr["beat"], slot=slot, style=style, nps=math.exp(lognps), audio=aud, pack=arr["pack"], meter=arr["meter"],
                                             seed=j, sty=(10 * arr["jump_share"], 10 * arr["hold_share"], 1))], dev)[0]
        ours.append(habits(np.array([st for _, st, _ in out])))
    res["habits_human_vs_model"] = {k: [float(np.mean([h[k] for h in human])), float(np.mean([h[k] for h in ours]))] for k in human[0]}
    json.dump(res, open(f"runs/{a.name}/eval_{a.split}.json", "w"), indent=1)
    print(json.dumps(res, indent=1))


def habits(state):
    """Simple pattern statistics of a chart, from its [steps, 4] panel states."""
    used = state > 0
    single = used.sum(1) == 1
    panel = used[single].argmax(1)
    same = panel[1:] == panel[:-1]
    return {"jump_share": float((used.sum(1) >= 2).mean()), "hold_share": float((state == 2).any(1).mean()),
            "same_panel_twice_in_a_row": float(same.mean()) if len(same) else 0.0,
            "left": float((panel == 0).mean()), "down": float((panel == 1).mean()), "up": float((panel == 2).mean()), "right": float((panel == 3).mean()),
            "left_right_alternation": float(((panel[1:] == 0) & (panel[:-1] == 3) | (panel[1:] == 3) & (panel[:-1] == 0)).mean()) if len(same) else 0.0}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["train", "eval"])
    ap.add_argument("--name", required=True)
    ap.add_argument("--steps", type=int, default=12000)
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--lr", type=float, default=5e-4)
    ap.add_argument("--eval-every", type=int, default=1000)
    ap.add_argument("--split", default="test")
    ap.add_argument("--no-audio", action="store_true")
    ap.add_argument("--d", type=int, default=256)          # 11-18: width, layers and heads (a4: 256, 6, 4)
    ap.add_argument("--layers", type=int, default=6)
    ap.add_argument("--heads", type=int, default=4)
    a = ap.parse_args()
    import sys; sys.path.insert(0, str(pathlib.Path(__file__).parent))
    train(a) if a.cmd == "train" else evaluate(a)
