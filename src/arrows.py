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

STYLES = {"ddr_ac": 0, "ddr_cs": 1, "itg": 2, "community": 3}
NTOK, NDUR, LOOK, CTX = 81, 40, 4, 192
NF = 2 * (LOOK + 1) + 4
NAUD = 30
POW3 = np.array([1, 3, 9, 27])
# every token as 4 panel states (0 nothing, 1 tap, 2 hold start)
TOK_PANELS = np.array([[(k // 3 ** p) % 3 for p in range(4)] for k in range(NTOK)])


JUMP = torch.tensor(((TOK_PANELS > 0).sum(1) >= 2).astype(np.float32))        # 1 for tokens that use two or more panels


def dur_class(beats):
    """Hold length in beats -> class. Quarter-beat steps up to 8 beats, then whole beats up to 16."""
    q = np.maximum(np.round(np.asarray(beats) * 4), 1)
    return np.where(q <= 32, q - 1, 32 + np.clip(np.ceil(q / 4) - 9, 0, 7)).astype(np.int64)


def dur_beats(cls):
    return (cls + 1) / 4 if cls < 32 else float(cls - 32 + 9)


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
    return {"state": state, "dur": dur, "held": held, "t": t, "beat": beat}


PERMS = [[0, 1, 2, 3], [3, 1, 2, 0], [0, 2, 1, 3], [3, 2, 1, 0]]      # identity, mirror L/R, flip U/D, both


class Arrows(nn.Module):
    def __init__(self, d=256, layers=6, heads=4, use_audio=True, n_packs=0):
        super().__init__()
        self.use_audio, self.n_packs = use_audio, n_packs
        if n_packs:                                          # a3: can be told whose style and which level number (0 = not told)
            self.pack, self.meter = nn.Embedding(n_packs + 1, d), nn.Embedding(26, d)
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

    def forward(self, f, sub, bar, prev, slot, style, lognps, aud=None, pack=None, meter=None):
        L = f.shape[1]
        x = self.feat(f) + self.sub(sub) + self.bar(bar) + self.prev(prev) + self.posn(torch.arange(L, device=f.device))
        if self.use_audio:
            x = x + self.aud(aud)
        x = x + (self.slot(slot) + self.style(style) + self.nps(lognps.unsqueeze(-1))).unsqueeze(1)
        if self.n_packs:
            x = x + (self.pack(pack) + self.meter(meter)).unsqueeze(1)
        mask = torch.triu(torch.full((L, L), float("-inf"), device=f.device), 1)
        return self.norm(self.tf(x, mask=mask))

    def dur_logits(self, h, tok):
        # a3: read the shared layers without training them (holds are rare; letting this head pull on them over-fitted)
        return self.dur((h.detach() if self.n_packs else h) + self.cur(tok)).unflatten(-1, (4, NDUR))


# ---------------------------------------------------------------- data
class Charts(torch.utils.data.Dataset):
    def __init__(self, split, n=None, augment=True):
        from place import usable
        idx = pickle.load(open("data/index.pkl", "rb"))
        from place3 import PACK_INDEX, meter_index
        self.items = [(dict(chart_arrays(c), song=s["id"], lag=s["lag"], pack=PACK_INDEX.get(s["pack"], 0), meter=meter_index(c["meter"])),
                       c["slot"], STYLES[s["style"]], math.log(c["nps"]))
                      for s in idx if s["split"] == split and usable(s) for c in s["charts"]]
        self.n, self.augment = n or len(self.items), augment

    def __len__(self):
        return self.n

    def __getitem__(self, i):
        rng = np.random.default_rng() if self.augment else np.random.default_rng(i)
        a, slot, style, lognps = self.items[rng.integers(len(self.items)) if self.augment else i % len(self.items)]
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
        aud = step_audio(mel, np.round(a["t"][sl] * 100).astype(int) + a["lag"])
        told = 0 if (self.augment and rng.random() < 0.25) else 1          # a quarter of the time: pack and level not given
        return (pad(f), pad(sub), pad(bar), pad(prev), np.int64(slot), np.int64(style), np.float32(lognps), pad(tok), pad(dur, -1), w, pad(aud),
                np.int64(a["pack"] * told), np.int64(a["meter"] * told))


def losses(model, batch):
    f, sub, bar, prev, slot, style, lognps, tok, dur, w, aud, pack, meter = batch
    h = model(f, sub, bar, prev, slot, style, lognps, aud, pack, meter)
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
    model = Arrows(use_audio=not a.no_audio, n_packs=len(PACK_INDEX)).to(dev)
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
            ck = {"model": model.state_dict(), "step": step, "val": r.tolist(), "use_audio": not a.no_audio, "n_packs": model.n_packs}
            torch.save(ck, out / "last.pt")
            if r[0] < best:
                best = r[0]
                torch.save(ck, out / "best.pt")


def load_model(name, dev):
    ck = torch.load(f"runs/{name}/best.pt", map_location="cpu")
    model = Arrows(use_audio=ck.get("use_audio", False), n_packs=ck.get("n_packs", 0)).to(dev).eval()
    model.load_state_dict(ck["model"], strict=False)       # older checkpoints have no audio layer; it is unused for them
    return model


@torch.no_grad()
def write_arrows(model, t, beat, slot, style, nps, dev, temperature=1.0, seed=0, max_feet=2, audio=None, jump_bias=0.0, pack=0, meter=0):
    """Sample arrows for steps at the given times/beats. Returns a list of (beat, panel states[4], hold lengths in beats[4]).
    audio: step_audio(mel, frames of the steps), needed by models trained with it.
    jump_bias: added to the score of every two-panel choice. Writing from its own earlier output the model drifts to
    slightly fewer jumps than humans use; a small positive value (set on validation charts) brings the rate back.
    Hard rules applied while sampling: never step on a panel that is still held; never need more than two feet."""
    g = torch.Generator().manual_seed(seed)
    n = len(t)
    state = np.zeros((n, 4), dtype=np.int64); hold_len = np.zeros((n, 4)); held = np.zeros((n, 4), dtype=np.float32)
    ends = np.full(4, -1e9)
    cond = (torch.tensor([slot], device=dev), torch.tensor([style], device=dev), torch.tensor([math.log(nps)], device=dev, dtype=torch.float32))
    who = (torch.tensor([pack], device=dev), torch.tensor([meter], device=dev)) if model.n_packs else ()
    for i in range(n):
        held[i] = ends > beat[i] + 1e-6
        a = max(0, i + 1 - CTX)
        lo, hi = max(a - 1, 0), min(n, i + 1 + LOOK)            # one row of history for the gap, a few rows ahead for look-ahead
        f, sub, bar = timing_features(t[lo:hi], beat[lo:hi], held[lo:hi])   # (arrows themselves never look ahead)
        f, sub, bar = f[a - lo: i + 1 - lo], sub[a - lo: i + 1 - lo], bar[a - lo: i + 1 - lo]
        prev = np.concatenate([[NTOK if a == 0 else state[a - 1] @ POW3], state[a:i] @ POW3]).astype(np.int64)
        aud = torch.from_numpy(audio[a:i + 1])[None].to(dev) if model.use_audio else None
        h = model(torch.from_numpy(f)[None].to(dev), torch.from_numpy(sub)[None].to(dev), torch.from_numpy(bar)[None].to(dev),
                  torch.from_numpy(prev)[None].to(dev), *cond, aud, *who)[0, -1]
        logits = model.tok(h).cpu() / temperature + jump_bias * JUMP
        busy = ends > beat[i] - 1e-6            # held now, or being released at this very step (that foot is not free yet,
        nheld = int(busy.sum())                 # and the hold's end marker occupies this cell of the chart)
        ok = np.array([(TOK_PANELS[k] > 0).sum() >= 1 and not (TOK_PANELS[k][busy] > 0).any()
                       and (TOK_PANELS[k] > 0).sum() + nheld <= max_feet for k in range(NTOK)])
        if not ok.any():                                       # both feet are busy holding: leave this step out
            continue
        logits[torch.from_numpy(~ok)] = float("-inf")
        k = int(torch.multinomial(torch.softmax(logits, -1), 1, generator=g))
        state[i] = TOK_PANELS[k]
        if (state[i] == 2).any():
            dl = model.dur_logits(h, torch.tensor(k, device=dev)).cpu() / temperature
            for p in np.flatnonzero(state[i] == 2):
                hold_len[i, p] = dur_beats(int(torch.multinomial(torch.softmax(dl[p], -1), 1, generator=g)))
                ends[p] = beat[i] + hold_len[i, p]
    return [(float(beat[i]), state[i].tolist(), hold_len[i].tolist()) for i in range(n) if state[i].any()]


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
        out = write_arrows(model, arr["t"], arr["beat"], slot, style, math.exp(lognps), dev, seed=j, audio=aud, pack=arr["pack"], meter=arr["meter"])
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
    a = ap.parse_args()
    import sys; sys.path.insert(0, str(pathlib.Path(__file__).parent))
    train(a) if a.cmd == "train" else evaluate(a)
