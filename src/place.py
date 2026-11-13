"""Step-timing model ("when do the feet move").

For every 10 ms of a song it outputs the chance that a step lands there, given
  - the sound (log-mel spectrogram),
  - what a pretrained beat tracker hears (beat / bar-start strength, position inside the beat, local tempo),
  - the kind of chart wanted (difficulty slot, chart family, steps per second).

Train:  python src/place.py train --name v1 [--no-beats] [--steps 12000]
Score:  python src/place.py eval --name v1 --split test
"""
import argparse, json, math, os, pathlib, pickle, time
os.environ.setdefault("PYTORCH_MPS_HIGH_WATERMARK_RATIO", "0.7")
os.environ.setdefault("PYTORCH_MPS_LOW_WATERMARK_RATIO", "0.0")
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F

ROOT = pathlib.Path("data")
FPS, WIN = 100, 2048
STYLES = {"ddr_ac": 0, "ddr_cs": 1, "itg": 2, "community": 3}
MEL_MEAN, MEL_STD = 2.1, 2.0            # measured over 300 songs
NBEAT, NPOS = 9, 2                      # beat-tracker columns, then position-in-song columns


def beat_features(logits50, beats, n):
    """Per-10ms-frame view of the beat tracker's output. Used identically in training and on new songs.
    Columns: beat strength, bar-start strength, sin/cos of the position inside the beat at 1x, 2x, 4x, log tempo,
    then how far into the song we are and how far from its end (each capped at 30 s) - human charts leave the first
    bars empty, and the model cannot know to do that unless it knows where the song starts."""
    out = np.zeros((n, NBEAT + NPOS), dtype=np.float32)
    sec = np.arange(n) / FPS
    out[:, NBEAT], out[:, NBEAT + 1] = np.minimum(sec, 30) / 30, np.minimum(sec[::-1], 30) / 30
    lg = np.repeat(np.clip(logits50.astype(np.float32), -10, 10) / 5, 2, axis=0)[:n]
    out[: len(lg), :2] = lg
    if len(beats) >= 4:
        t = np.arange(n) / FPS
        k = np.arange(len(beats))
        pos = np.interp(t, beats, k)                                    # beat number at each frame
        first, last = beats[1] - beats[0], beats[-1] - beats[-2]          # carry the grid on before/after the tracked beats
        pos = np.where(t < beats[0], (t - beats[0]) / first, pos)
        pos = np.where(t > beats[-1], k[-1] + (t - beats[-1]) / last, pos)
        ph = 2 * np.pi * (pos % 1.0)
        for i, m in enumerate((1, 2, 4)):
            out[:, 2 + 2 * i], out[:, 3 + 2 * i] = np.sin(m * ph), np.cos(m * ph)
        ibi = np.interp(t, beats[:-1], np.diff(beats))
        out[:, 8] = np.log2(60 / np.clip(ibi, 0.15, 3) / 120)
    return out


class Placer(nn.Module):
    def __init__(self, d=256, layers=6, heads=4, use_beats=True, use_pos=True):
        super().__init__()
        self.use_beats, self.use_pos = use_beats, use_pos
        self.posf = nn.Linear(NPOS, d)
        conv = lambda i, o, k, fs=1: [nn.Conv2d(i, o, k, stride=(1, fs), padding=(k[0] // 2, k[1] // 2)), nn.BatchNorm2d(o), nn.ReLU(), nn.MaxPool2d((1, 2))]
        self.stem = nn.Sequential(*conv(1, 32, (7, 3), 2), *conv(32, 64, (3, 3)), *conv(64, 64, (3, 3)))   # 80 bands -> 5
        self.proj = nn.Linear(320, d)
        self.beat = nn.Linear(NBEAT, d)
        self.slot, self.style, self.nps = nn.Embedding(6, d), nn.Embedding(4, d), nn.Linear(1, d)
        # the transformer (long-range rhythm) runs at 25 frames/second; exact timing comes from the 100/s path it is joined with
        self.down = nn.Sequential(nn.Conv1d(d, d, 4, stride=2, padding=1), nn.GELU(), nn.Conv1d(d, d, 4, stride=2, padding=1))
        self.pos = nn.Conv1d(d, d, 31, padding=15, groups=16)               # convolutional position signal
        self.tf = nn.TransformerEncoder(nn.TransformerEncoderLayer(d, heads, 4 * d, 0.1, "gelu", batch_first=True, norm_first=True), layers)
        self.up = nn.Sequential(nn.ConvTranspose1d(d, d, 4, stride=2, padding=1), nn.GELU(), nn.ConvTranspose1d(d, d, 4, stride=2, padding=1))
        self.head = nn.Sequential(nn.Conv1d(2 * d, 128, 5, padding=2), nn.GELU(), nn.Conv1d(128, 1, 1))

    def forward(self, mel, beat, slot, style, lognps):
        x = self.stem(((mel - MEL_MEAN) / MEL_STD).unsqueeze(1))            # [B, 64, T, 5]
        x = self.proj(x.permute(0, 2, 1, 3).flatten(2))                     # [B, T, d]
        if self.use_beats:
            x = x + self.beat(beat[..., :NBEAT])
        if self.use_pos:
            x = x + self.posf(beat[..., NBEAT:])
        x = x + (self.slot(slot) + self.style(style) + self.nps(lognps.unsqueeze(-1))).unsqueeze(1)
        fine = x.transpose(1, 2)
        h = self.down(fine)
        h = (h + self.pos(h)).transpose(1, 2)
        h = self.up(self.tf(h).transpose(1, 2))
        return self.head(torch.cat([fine, h], 1)).squeeze(1)                # [B, T] logits


# ---------------------------------------------------------------- data
_index = None


def index():
    global _index
    if _index is None:
        _index = pickle.load(open(ROOT / "index.pkl", "rb"))
    return _index


def usable(s):
    """Songs whose charts line up with their audio (see index.py: the sync check)."""
    return s["lag_z"] >= 2.5 and abs(s["lag"]) <= 7


def song_inputs(s):
    mel = np.load(ROOT / "feat" / f"{s['id']}.npy", mmap_mode="r")
    b = np.load(ROOT / "beats" / f"{s['id']}.npz")
    return mel, beat_features(b["logits"], b["beats"], mel.shape[0])


def onset_frames(s, c, shift=True):
    """Frame numbers of the chart's steps, moved by the song's measured sync shift so labels sit on the sound."""
    f = np.round(c["t"][c["is_step"]] * FPS).astype(int) + (s["lag"] if shift else 0)
    return f[(f >= 0) & (f < s["frames"])]


class Windows(torch.utils.data.Dataset):
    def __init__(self, n):
        self.songs = [i for i, s in enumerate(index()) if s["split"] == "train" and usable(s)]
        self.n = n

    def __len__(self):
        return self.n

    def __getitem__(self, i):
        rng = np.random.default_rng()
        s = index()[self.songs[rng.integers(len(self.songs))]]
        c = s["charts"][rng.integers(len(s["charts"]))]
        mel, beat = song_inputs(s)
        T = mel.shape[0]
        a = int(rng.integers(0, max(T - WIN, 0) + 1))
        m = np.full((WIN, 80), math.log(1e-4), dtype=np.float32)
        b = np.zeros((WIN, NBEAT + NPOS), dtype=np.float32)
        n = min(WIN, T - a)
        m[:n], b[:n] = mel[a:a + n], beat[a:a + n]
        m[:n] += rng.uniform(-0.7, 0.7)                                   # random loudness
        f0 = rng.integers(0, 72); m[:, f0:f0 + rng.integers(0, 9)] = MEL_MEAN   # blank out a narrow frequency band
        y = np.zeros(WIN, dtype=np.float32)
        on = onset_frames(s, c) - a
        for off, v in ((-1, 0.25), (1, 0.25), (0, 1.0)):
            j = on + off
            j = j[(j >= 0) & (j < n)]
            y[j] = np.maximum(y[j], v)
        w = np.zeros(WIN, dtype=np.float32); w[:n] = 1
        return m, b, c["slot"], STYLES[s["style"]], np.float32(math.log(c["nps"])), y, w


# ---------------------------------------------------------------- inference and scoring
@torch.no_grad()
def predict(model, mel, beat, slot, style, nps, dev):
    """Whole-song step probabilities, from overlapping windows (each frame is taken from the window where it is most central)."""
    T = mel.shape[0]
    starts = list(range(0, max(T - WIN, 0) + 1, WIN // 2))
    if starts[-1] + WIN < T:
        starts.append(T - WIN)
    out = np.zeros(T, dtype=np.float32)
    best = np.full(T, -1.0)
    for i in range(0, len(starts), 16):
        chunk = starts[i:i + 16]
        m = np.full((len(chunk), WIN, 80), math.log(1e-4), dtype=np.float32)
        b = np.zeros((len(chunk), WIN, NBEAT + NPOS), dtype=np.float32)
        for j, a in enumerate(chunk):
            n = min(WIN, T - a)
            m[j, :n], b[j, :n] = mel[a:a + n], beat[a:a + n]
        k = len(chunk)
        p = torch.sigmoid(model(torch.from_numpy(m).to(dev), torch.from_numpy(b).to(dev),
                                torch.full((k,), slot, device=dev), torch.full((k,), style, device=dev),
                                torch.full((k,), math.log(nps), device=dev, dtype=torch.float32))).cpu().numpy()
        central = 1 - np.abs(np.arange(WIN) - WIN / 2) / (WIN / 2)
        for j, a in enumerate(chunk):
            n = min(WIN, T - a)
            better = central[:n] > best[a:a + n]
            out[a:a + n][better] = p[j, :n][better]
            best[a:a + n][better] = central[:n][better]
    return out


def peaks(prob, thr=None, count=None):
    """Local maxima of the probability curve. Either all above thr, or the `count` strongest."""
    sm = np.convolve(prob, np.hamming(5) / np.hamming(5).sum(), "same")
    idx = np.flatnonzero((sm[1:-1] > sm[:-2]) & (sm[1:-1] >= sm[2:])) + 1
    if count is not None:
        idx = np.sort(idx[np.argsort(-sm[idx])[:count]])
        return idx, sm[idx]
    idx = idx[sm[idx] >= thr]
    return idx, sm[idx]


def prf(ref_frames, est_frames, tol=2):
    """Precision / recall / F1 with one-to-one matching inside +-tol frames (2 frames = 20 ms)."""
    import mir_eval
    if len(est_frames) == 0 or len(ref_frames) == 0:
        return 0.0, 0.0, 0.0
    f, p, r = mir_eval.onset.f_measure(np.asarray(ref_frames) / FPS, np.asarray(est_frames) / FPS, window=tol / FPS + 1e-4)
    return p, r, f


def load_model(name, dev):
    ck = torch.load(f"runs/{name}/best.pt", map_location="cpu")
    ck["model"] = {k: v for k, v in ck["model"].items() if ck.get("use_pos", False) or not k.startswith("posf.")}
    model = Placer(use_beats=ck["use_beats"], use_pos=ck.get("use_pos", False)).to(dev).eval()
    model.load_state_dict(ck["model"], strict=False)
    return model, ck


def score_songs(model, songs, dev):
    """Mean F1 over the given songs (all their charts), at whichever single threshold suits this checkpoint best.
    Used to pick the best checkpoint; a fixed threshold made that choice noisy, because calibration drifts during training."""
    probs = []
    for s in songs:
        mel, beat = song_inputs(s)
        for c in s["charts"]:
            probs.append((onset_frames(s, c), predict(model, mel, beat, c["slot"], STYLES[s["style"]], c["nps"], dev)))
    return max(float(np.mean([prf(ref, peaks(p, t)[0])[2] for ref, p in probs])) for t in (0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5))


def train(a):
    dev = torch.device("mps")
    out = pathlib.Path("runs") / a.name; out.mkdir(parents=True, exist_ok=True)
    model = Placer(use_beats=not a.no_beats).to(dev)
    print(f"{sum(p.numel() for p in model.parameters()) / 1e6:.1f}M parameters", flush=True)
    dl = torch.utils.data.DataLoader(Windows(a.steps * a.batch), batch_size=a.batch, num_workers=6, persistent_workers=True, drop_last=True)
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=0.01)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, a.lr, total_steps=a.steps, pct_start=0.05)
    val = [s for s in index() if s["split"] == "val" and usable(s)][:: 3][:60]
    best, t0, run = -1, time.time(), 0.0
    log = open(out / "log.jsonl", "a")
    for step, batch in enumerate(dl, 1):
        m, b, slot, style, nps, y, w = (x.to(dev) for x in batch)
        loss = (F.binary_cross_entropy_with_logits(model(m, b, slot, style, nps), y, reduction="none") * w).sum() / w.sum()
        opt.zero_grad(set_to_none=True); loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step(); sched.step()
        run = loss.item() if step == 1 else 0.98 * run + 0.02 * loss.item()
        if step % 100 == 0:
            print(f"step {step} loss {run:.4f} {(time.time() - t0) / step:.2f}s/step", flush=True)
        if step % a.eval_every == 0 or step == a.steps:
            model.eval(); f = score_songs(model, val, dev); model.train()
            log.write(json.dumps({"step": step, "loss": run, "val_f1": f, "minutes": (time.time() - t0) / 60}) + "\n"); log.flush()
            print(f"== step {step} val F1 {f:.4f} (best {max(best, f):.4f})", flush=True)
            ck = {"model": model.state_dict(), "use_beats": not a.no_beats, "use_pos": True, "step": step, "val_f1": f}
            torch.save(ck, out / "last.pt")
            if f > best:
                best = f
                torch.save(ck, out / "best.pt")


def typical_nps():
    """Median steps-per-second of training charts for each (chart family, difficulty): what we ask for when nothing
    about the particular chart is known."""
    out = {}
    for s in index():
        if s["split"] == "train" and usable(s):
            for c in s["charts"]:
                out.setdefault((s["style"], c["slot"]), []).append(c["nps"])
    return {k: float(np.median(v)) for k, v in out.items()}


def evaluate(a):
    """Full scoring on a split: per difficulty slot and per chart family, at two timing tolerances, with the threshold
    chosen on validation songs only. Also the 'right number of steps' variant, which keeps the N strongest peaks.
    --typical: do not tell the model the human chart's steps-per-second; give it the typical value for that difficulty."""
    dev = torch.device("mps")
    model, ck = load_model(a.name, dev)
    typ = typical_nps() if a.typical else None
    def run(split):
        rows = []
        for s in (s for s in index() if s["split"] == split and usable(s)):
            mel, beat = song_inputs(s)
            for c in s["charts"]:
                nps = typ.get((s["style"], c["slot"]), c["nps"]) if typ else c["nps"]
                rows.append((s, c, predict(model, mel, beat, c["slot"], STYLES[s["style"]], nps, dev)))
        return rows
    grid = np.arange(0.05, 0.9, 0.025)
    thr = {}
    val = run("val")
    for slot in range(6):
        sub = [(s, c, p) for s, c, p in val if c["slot"] == slot]
        thr[slot] = float(grid[int(np.argmax([np.mean([prf(onset_frames(s, c), peaks(p, t)[0])[2] for s, c, p in sub]) for t in grid]))]) if sub else 0.3
    # second set of thresholds for generating charts: the ones at which the model writes as many steps as humans do
    # (median over validation charts of predicted/human step count = 1). F1 is nearly flat around its optimum, so this
    # costs almost nothing in F1 and keeps difficulty honest.
    fine = np.arange(0.05, 0.8, 0.0125)
    thr_density = {}
    for slot in range(6):
        sub = [(s, c, p) for s, c, p in val if c["slot"] == slot]
        thr_density[slot] = float(fine[int(np.argmin([abs(np.median([len(peaks(p, t)[0]) / len(onset_frames(s, c)) for s, c, p in sub]) - 1) for t in fine]))]) if sub else 0.3
    rows = run(a.split) if a.split != "val" else val
    res = []
    for s, c, p in rows:
        ref = onset_frames(s, c)
        est = peaks(p, thr[c["slot"]])[0]
        res.append({"id": s["id"], "style": s["style"], "slot": c["slot"], "n": len(ref),
                    "p": prf(ref, est)[0], "r": prf(ref, est)[1], "f20": prf(ref, est)[2], "f50": prf(ref, est, 5)[2],
                    "f20_topn": prf(ref, peaks(p, count=len(ref))[0])[2]})
    json.dump({"thresholds": thr, "thresholds_density": thr_density, "charts": res, "checkpoint_step": ck["step"]}, open(f"runs/{a.name}/eval_{a.split}{'_typical' if a.typical else ''}.json", "w"))
    names = ["Beginner", "Easy", "Medium", "Hard", "Challenge", "Edit"]
    mean = lambda rs, k: np.mean([r[k] for r in rs]) if rs else float("nan")
    print(f"{a.name} on {a.split}{' (typical density, not the chart\'s own)' if a.typical else ''}: {len(res)} charts from {len({r['id'] for r in res})} songs; thresholds {({names[k]: round(v, 3) for k, v in thr.items()})}")
    print("thresholds that match human step counts:", {names[k]: round(v, 3) for k, v in thr_density.items()})
    print(f"{'group':12s} {'charts':>6s} {'prec':>6s} {'recall':>6s} {'F1@20ms':>8s} {'F1@50ms':>8s} {'F1 topN':>8s}")
    groups = [("ALL", res)] + [(names[k], [r for r in res if r["slot"] == k]) for k in range(6)] + [(st, [r for r in res if r["style"] == st]) for st in STYLES]
    for g, rs in groups:
        print(f"{g:12s} {len(rs):6d} {mean(rs, 'p'):6.3f} {mean(rs, 'r'):6.3f} {mean(rs, 'f20'):8.3f} {mean(rs, 'f50'):8.3f} {mean(rs, 'f20_topn'):8.3f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["train", "eval"])
    ap.add_argument("--name", required=True)
    ap.add_argument("--no-beats", action="store_true")
    ap.add_argument("--steps", type=int, default=12000)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr", type=float, default=4e-4)
    ap.add_argument("--eval-every", type=int, default=1000)
    ap.add_argument("--split", default="test")
    ap.add_argument("--typical", action="store_true")
    a = ap.parse_args()
    train(a) if a.cmd == "train" else evaluate(a)
