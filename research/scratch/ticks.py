"""Vocal syllables as percussive ticks where the drums have dropped out: does the timing model then chart the vocal?
python ticks.py <audio> <stems npz from kunta.py> [from] [to]"""
import sys, json, numpy as np, torch
sys.path.insert(0, "src")
from prep import decode, logmel, SR
from beats import track_steps
from nets import drive, torch_runner
from place import beat_features, STYLES, FPS, NBEAT
from place3 import predict_steps, PACK_INDEX, load_model as load_placer
from arrows import load_model as load_arrows
path = sys.argv[1]; k = np.load(sys.argv[2]); a, b = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (90, 185)
loud, rise = k["loud"], k["rise"]; T = len(loud)
sm = lambda x, n: np.convolve(x, np.ones(n) / n, "same")
def carry(loud, win=200):
    """Per 10 ms frame, 0..1: the drums have dropped well below their usual level while the vocal is at its usual level."""
    d, v = sm(loud[:, 0], win), sm(loud[:, 3], win)
    return sm(np.clip((np.median(d) - d - 0.25) / 0.25, 0, 1) * (v > np.median(loud[:, 3]) - 0.2), 100)
def ticks(wav, loud, rise, gain):
    """The song with a short burst of noise at every vocal sound start inside carried stretches, louder for stronger starts."""
    w = carry(loud); zv = (rise[:, 3] - rise[:, 3].mean()) / (rise[:, 3].std() + 1e-6)
    pk = np.flatnonzero((zv[1:-1] > 1.0) & (zv[1:-1] >= zv[:-2]) & (zv[1:-1] > zv[2:]) & (w[1:-1] > 0.05)) + 1
    out = wav.copy(); rms = float(np.sqrt(np.mean(wav ** 2))); n = int(0.04 * SR); rng = np.random.default_rng(0)
    burst = rng.standard_normal(n).astype(np.float32) * np.exp(-np.arange(n) / (0.008 * SR)).astype(np.float32)
    for f in pk:
        i = int(f / FPS * SR)
        if i + n < len(out):
            out[i:i + n] += gain * rms * w[f] * min(zv[f] / 3.0, 1.0) * burst
    return out, w, pk
wav = decode(path); meta = json.load(open("runs/meta.json")); dev = torch.device("mps")
variants = {"as is": wav}
for g in (1.0, 2.0, 4.0):
    variants[f"ticks x{g:g}"], w, pk = ticks(wav, loud, rise, g)
print(f"{len(pk)} vocal sound starts get a tick; carried stretches cover {np.mean(w > 0.5):.1%} of the song")
placer, arrow = load_placer(meta["placer"], dev)[0], load_arrows(meta["arrows"], dev)
def gen():
    logits, beats, downs = yield from track_steps(decode(path, 22050)); P = {}
    for name, x in variants.items():
        mel = logmel(x); bf = beat_features(logits, beats, mel.shape[0]); bf[:, NBEAT:] = 1.0
        for lv in (3, 8, 12, 19):
            P[f"{name}|{lv}"] = yield from predict_steps(mel, bf, int(meta["level_slots"][str(lv)]), STYLES["ddr_ac"], pack=PACK_INDEX.get(meta.get("pack"), 0), meter=lv)
    return P
P = drive(gen(), torch_runner(dev, placer, arrow))
def sure(p, s):
    q = p[s * FPS:(s + 5) * FPS]; return int(((q[1:-1] >= 0.5) & (q[1:-1] >= q[:-2]) & (q[1:-1] > q[2:])).sum())
print("moments the timing model is sure of, per 5 s, level 3 / 8 / 12 / 19:   carried | vocal starts | " + "   |   ".join(f"{k:^15s}" for k in variants))
for s in range(a, b, 5):
    print(f"{s:4d}-{s + 5:<3d}  {w[s * FPS:(s + 5) * FPS].mean():4.0%} | {int(((pk >= s * FPS) & (pk < (s + 5) * FPS)).sum()):3d} | " + " | ".join(" ".join(f"{sure(P[f'{k}|{lv}'], s):3d}" for lv in (3, 8, 12, 19)) for k in variants))
tot = lambda name, lv, m: sum(sure(P[f"{name}|{lv}"], s) for s in range(0, T // FPS - 5, 5) if (w[s * FPS:(s + 5) * FPS].mean() > 0.5) == m) / max(sum(1 for s in range(0, T // FPS - 5, 5) if (w[s * FPS:(s + 5) * FPS].mean() > 0.5) == m), 1) / 5
for name in variants:
    print(f"  {name:10s} sure moments per second, carried stretches vs the rest: " + "; ".join(f"level {lv}: {tot(name, lv, True):.1f} vs {tot(name, lv, False):.1f}" for lv in (3, 8, 12, 19)))
