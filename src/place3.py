"""Timing model v3: same listening network as place.py, but it can be told more about the chart that is wanted.

What it can be told (each may also be left out; training drops them at random so every combination works):
  difficulty slot + chart family   always
  level number                     "give me a 9" - the number printed next to the chart in the game
  pack                             whose style: which game release / fan pack the chart should resemble
  steps per second                 only for reference runs; a player would not normally specify this

Why: with one fixed cut-off, v2 scored 0.76 on the benchmark, but 0.78-0.80 whenever it knew how dense the particular
chart should be. The level number and the pack carry most of that information, and a player really does supply them.

Also new: a second output that marks where ANY chart of the song steps (extra supervision for the listening part),
and evaluation with a running average of the weights, which is steadier than the last step's weights.

Train:  python src/place3.py train --name v3 [--steps 12000]
Score:  python src/bench.py v3 level        (see bench.py)
"""
import argparse, copy, json, math, os, pathlib, sys, time
os.environ.setdefault("PYTORCH_MPS_HIGH_WATERMARK_RATIO", "0.7")
os.environ.setdefault("PYTORCH_MPS_LOW_WATERMARK_RATIO", "0.0")
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
from place import Placer, index, usable, song_inputs, onset_frames, peaks, prf, STYLES, FPS, WIN, NBEAT, NPOS, MEL_MEAN, MEL_STD
from packs import STYLE_OF, ORDER

PACK_INDEX = {pid: i + 1 for i, pid in enumerate(ORDER)}                 # 0 = pack not specified; ORDER only ever grows at the end
NMETER = 26                                                               # level numbers 1..25; 0 = not specified


def meter_index(m):
    return int(m) if 1 <= m <= 25 else 0


class Placer3(Placer):
    def __init__(self, n_packs=len(PACK_INDEX), d=256, **kw):
        super().__init__(d=d, **kw)
        del self.slot, self.style, self.nps
        self.e_slot, self.e_style = nn.Embedding(6, 64), nn.Embedding(4, 32)
        self.e_pack, self.e_meter = nn.Embedding(n_packs + 1, 64), nn.Embedding(NMETER, 64)
        self.cond = nn.Sequential(nn.Linear(64 + 32 + 64 + 64 + 2, d), nn.GELU(), nn.Linear(d, d))
        self.head = nn.Sequential(nn.Conv1d(2 * d, 128, 5, padding=2), nn.GELU(), nn.Conv1d(128, 2, 1))

    def forward(self, mel, beat, slot, style, pack, meter, lognps, told):
        """lognps is ignored where told == 0. Returns logits [B, 2, T]: this chart's steps, any chart's steps."""
        x = self.stem(((mel - MEL_MEAN) / MEL_STD).unsqueeze(1))
        x = self.proj(x.permute(0, 2, 1, 3).flatten(2))
        if self.use_beats:
            x = x + self.beat(beat[..., :NBEAT])
        x = x + self.posf(beat[..., NBEAT:])
        c = torch.cat([self.e_slot(slot), self.e_style(style), self.e_pack(pack), self.e_meter(meter),
                       (lognps * told).unsqueeze(-1), told.unsqueeze(-1)], -1)
        x = x + self.cond(c).unsqueeze(1)
        fine = x.transpose(1, 2)
        h = self.down(fine)
        h = (h + self.pos(h)).transpose(1, 2)
        h = self.up(self.tf(h).transpose(1, 2))
        return self.head(torch.cat([fine, h], 1))


def soft_target(frames, a, n):
    """1 on each step's frame, 0.25 on its two neighbours, inside the window that starts at frame a and has n real frames."""
    y = np.zeros(WIN, dtype=np.float32)
    on = frames - a
    for off, v in ((-1, 0.25), (1, 0.25), (0, 1.0)):
        j = on + off
        j = j[(j >= 0) & (j < n)]
        y[j] = np.maximum(y[j], v)
    return y


class Windows3(torch.utils.data.Dataset):
    def __init__(self, n, quality=False, fanmix=True):
        """quality: draw songs in proportion to their quality weight (src/quality.py) and tell the model the unified
        level number; otherwise every usable song is equally likely and the pack's own number is used.
        fanmix=False leaves out the fan-made DDR mixes added last (to measure quality weighting on its own)."""
        from packs import FANMIX
        self.songs = [i for i, s in enumerate(index()) if s["split"] == "train" and usable(s) and (s.get("q", 1.0) > 0 or not quality)
                      and (fanmix or s["pack"] not in FANMIX)]
        w = np.array([index()[i].get("q", 1.0) if quality else 1.0 for i in self.songs])
        self.p, self.level_key, self.n = w / w.sum(), "level" if quality else "meter", n

    def __len__(self):
        return self.n

    def __getitem__(self, i):
        rng = np.random.default_rng()
        s = index()[self.songs[rng.choice(len(self.songs), p=self.p)]]
        c = s["charts"][rng.integers(len(s["charts"]))]
        mel, beat = song_inputs(s)
        T = mel.shape[0]
        a = int(rng.integers(0, max(T - WIN, 0) + 1))
        m = np.full((WIN, 80), math.log(1e-4), dtype=np.float32)
        b = np.zeros((WIN, NBEAT + NPOS), dtype=np.float32)
        n = min(WIN, T - a)
        m[:n], b[:n] = mel[a:a + n], beat[a:a + n]
        m[:n] += rng.uniform(-0.7, 0.7)
        f0 = rng.integers(0, 72); m[:, f0:f0 + rng.integers(0, 9)] = MEL_MEAN
        y = soft_target(onset_frames(s, c), a, n)
        y_any = soft_target(np.unique(np.concatenate([onset_frames(s, x) for x in s["charts"]])), a, n)
        w = np.zeros(WIN, dtype=np.float32); w[:n] = 1
        # what the model is told this time: nothing extra / level+pack / level+pack+density / a random mix
        u = rng.random()
        give_pack, give_meter, told = (0, 0, 0) if u < 0.25 else (1, 1, 0) if u < 0.55 else (1, 1, 1) if u < 0.8 else tuple(rng.integers(0, 2, 3))
        return (m, b, c["slot"], STYLES[s["style"]], PACK_INDEX.get(s["pack"], 0) * give_pack, meter_index(c.get(self.level_key, c["meter"])) * give_meter,
                np.float32(math.log(c["nps"])), np.float32(told), np.stack([y, y_any]), w)


def condition(s, c, mode, level_key="meter"):
    """(pack index, level index, steps per second or None) the model is given in each scoring mode.
    level_key: "meter" = the pack's own level number; "level" = the unified one (models trained with --quality)."""
    if mode == "slot":
        return 0, 0, None
    lv = meter_index(c.get(level_key, c["meter"]))
    return PACK_INDEX.get(s["pack"], 0), lv, (c["nps"] if mode == "told" else None)


def predict3(model, mel, beat, slot, style, dev, pack=0, meter=0, nps=None):
    """predict_steps with the PyTorch timing model on this computer."""
    from nets import drive, torch_runner
    return drive(predict_steps(mel, beat, slot, style, pack, meter, nps), torch_runner(dev, placer=model))


def predict_steps(mel, beat, slot, style, pack=0, meter=0, nps=None):
    """Generator (nets.drive): whole-song step probabilities from overlapping windows (each frame comes from the window
    where it is most central)."""
    T = mel.shape[0]
    starts = list(range(0, max(T - WIN, 0) + 1, WIN // 2))
    if starts[-1] + WIN < T:
        starts.append(T - WIN)
    out, best = np.zeros(T, dtype=np.float32), np.full(T, -1.0)
    central = 1 - np.abs(np.arange(WIN) - WIN / 2) / (WIN / 2)
    for i in range(0, len(starts), 16):
        chunk = starts[i:i + 16]
        k = len(chunk)
        m = np.full((k, WIN, 80), math.log(1e-4), dtype=np.float32)
        b = np.zeros((k, WIN, NBEAT + NPOS), dtype=np.float32)
        for j, a in enumerate(chunk):
            n = min(WIN, T - a)
            m[j, :n], b[j, :n] = mel[a:a + n], beat[a:a + n]
        full = lambda v, dt=np.int64: np.full(k, v, dt)
        p = (yield "placer", dict(mel=m, beat=b, slot=full(slot), style=full(style), pack=full(pack), meter=full(meter),
                                  lognps=full(math.log(nps) if nps else 0.0, np.float32), told=full(1.0 if nps else 0.0, np.float32)))[0]
        for j, a in enumerate(chunk):
            n = min(WIN, T - a)
            better = central[:n] > best[a:a + n]
            out[a:a + n][better] = p[j, :n][better]
            best[a:a + n][better] = central[:n][better]
    return out


def load_model(name, dev, which="best"):
    ck = torch.load(f"runs/{name}/{which}.pt", map_location="cpu")
    # pack numbers are positions in packs.ORDER; packs may be appended there, but never inserted or removed
    assert ck["packs"] == ORDER[:len(ck["packs"])], "src/packs.py ORDER changed under this model: its pack numbers no longer match"
    model = Placer3(n_packs=ck["n_packs"], use_beats=ck["use_beats"]).to(dev).eval()
    model.load_state_dict(ck["model"])
    return model, ck


def score_songs(model, songs, dev, mode="level", level_key="meter"):
    probs = []
    for s in songs:
        mel, beat = song_inputs(s)
        for c in s["charts"]:
            pack, meter, nps = condition(s, c, mode, level_key)
            probs.append((onset_frames(s, c), predict3(model, mel, beat, c["slot"], STYLES[s["style"]], dev, pack, meter, nps)))
    return max(float(np.mean([prf(ref, peaks(p, t)[0])[2] for ref, p in probs])) for t in (0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5))


def train(a):
    dev = torch.device("mps")
    out = pathlib.Path("runs") / a.name; out.mkdir(parents=True, exist_ok=True)
    model = Placer3(use_beats=not a.no_beats).to(dev)
    if a.init:                                                   # continue from an earlier model instead of from scratch
        sd = torch.load(f"runs/{a.init}/best.pt", map_location="cpu")["model"]
        old, new = sd["e_pack.weight"], model.e_pack.weight.data.clone()
        if len(old) < len(new):                                  # packs added since: they start out as "pack not specified"
            new[:] = old[0]; new[:len(old)] = old; sd["e_pack.weight"] = new
        model.load_state_dict(sd)
    ema = copy.deepcopy(model).eval()
    level_key = "level" if a.quality else "meter"
    print(f"{sum(p.numel() for p in model.parameters()) / 1e6:.1f}M parameters; {len(PACK_INDEX)} packs", flush=True)
    dl = torch.utils.data.DataLoader(Windows3(a.steps * a.batch, a.quality, not a.no_fanmix), batch_size=a.batch, num_workers=6, persistent_workers=True, drop_last=True)
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=0.01)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, a.lr, total_steps=a.steps, pct_start=0.05)
    val = [s for s in index() if s["split"] == "val" and usable(s)][:: 4][:60]
    if a.quality:                                                # choose checkpoints on official charts, the ones we trust most
        val = [s for s in index() if s["split"] == "val" and usable(s) and s.get("gold")][:: 2][:60]
    best, t0, run = -1, time.time(), 0.0
    log = open(out / "log.jsonl", "a")
    for step, batch in enumerate(dl, 1):
        m, b, slot, style, pack, meter, nps, told, y, w = (x.to(dev) for x in batch)
        bce = F.binary_cross_entropy_with_logits(model(m, b, slot, style, pack, meter, nps, told), y, reduction="none") * w.unsqueeze(1)
        main, aux = bce[:, 0].sum() / w.sum(), bce[:, 1].sum() / w.sum()
        opt.zero_grad(set_to_none=True); (main + 0.3 * aux).backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step(); sched.step()
        with torch.no_grad():                                   # running average of the weights
            d = min(0.999, (1 + step) / (10 + step))
            for pe, pm in zip(ema.parameters(), model.parameters()):
                pe.lerp_(pm, 1 - d)
        run = main.item() if step == 1 else 0.98 * run + 0.02 * main.item()
        if step % 100 == 0:
            print(f"step {step} loss {run:.4f} {(time.time() - t0) / step:.2f}s/step", flush=True)
        if step % a.eval_every == 0 or step == a.steps:
            ema.load_state_dict({**ema.state_dict(), **{k: v for k, v in model.state_dict().items() if "running_" in k or "num_batches" in k}})
            f = score_songs(ema, val, dev, level_key=level_key)
            log.write(json.dumps({"step": step, "loss": run, "val_f1_level_mode": f, "minutes": (time.time() - t0) / 60}) + "\n"); log.flush()
            print(f"== step {step} val F1 (told level+pack) {f:.4f} (best {max(best, f):.4f})", flush=True)
            ck = {"model": ema.state_dict(), "use_beats": not a.no_beats, "n_packs": len(PACK_INDEX), "packs": list(ORDER), "step": step, "val_f1": f, "level_key": level_key}
            torch.save(ck, out / "last.pt")
            if f > best:
                best = f
                torch.save(ck, out / "best.pt")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["train"])
    ap.add_argument("--name", required=True)
    ap.add_argument("--no-beats", action="store_true")
    ap.add_argument("--steps", type=int, default=12000)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr", type=float, default=4e-4)
    ap.add_argument("--eval-every", type=int, default=1000)
    ap.add_argument("--quality", action="store_true", help="draw better-made charts more often; use unified level numbers (src/quality.py)")
    ap.add_argument("--init", help="start from this model's weights (fine-tuning)")
    ap.add_argument("--no-fanmix", action="store_true", help="leave out the fan-made DDR mixes")
    train(ap.parse_args())
