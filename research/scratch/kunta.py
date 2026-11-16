"""What does the generator hear in a song, five seconds at a time? python kunta.py <audio> <out.npz> [from] [to]"""
import sys, json, numpy as np, torch
sys.path.insert(0, "src")
from prep import decode, logmel
from beats import track_steps
from nets import drive, torch_runner
from place import beat_features, STYLES, FPS, NBEAT
from place3 import predict_steps, PACK_INDEX, load_model as load_placer
from arrows import load_model as load_arrows
from chart import tempo_map, onset_strength
from generate import audible
import hear, stems_study, bars
path, out = sys.argv[1], sys.argv[2]; a, b = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (90, 185)
meta = json.load(open("runs/meta.json")); dev = torch.device("mps")
mel = logmel(decode(path)); st = hear.stems({"audio": path}, "mps")
placer, arrow = load_placer(meta["placer"], dev)[0], load_arrows(meta["arrows"], dev)
def gen():
    logits, beats, downs = yield from track_steps(decode(path, 22050))
    grid, info = tempo_map(beats, downs, onset=onset_strength(mel)); bf = beat_features(logits, beats, mel.shape[0]); bf[:, NBEAT:] = 1.0
    probs = {}
    for lv in (3, 8, 12, 15, 19):
        probs[lv] = yield from predict_steps(mel, bf, int(meta["level_slots"][str(lv)]), STYLES["ddr_ac"], pack=PACK_INDEX.get(meta.get("pack"), 0), meter=lv)
    return grid, info, probs, beats
grid, info, probs, beats = drive(gen(), torch_runner(dev, placer, arrow))
T = mel.shape[0]; z = bars.onset_z(mel, T); ev = audible(mel); flags = stems_study.onset_flags(st)
loud = np.stack([st[:, k * 22 + 20] for k in range(4)], 1)          # per stem loudness
np.savez(out, mel=mel.astype(np.float16), z=z, ev=ev, flags=flags, loud=loud, rise=np.stack([st[:, k * 22 + 21] for k in range(4)], 1), beats=beats, bpm=info["bpm"],
         t0=float(grid.time_at(0.0)), **{f"p{lv}": p for lv, p in probs.items()})
print(info)
tick = np.arange(0, int(grid.beat_at(T / FPS) * 4)) / 4; fr = np.clip(np.round(grid.time_at(tick) * FPS).astype(int), 0, T - 1)     # every 16th position
heard = bars.near(z, fr) > 0.5
print(f"{'seconds':>8s} | timing model: moments it is sure of (50%+) at level 3, 8, 12, 19 | 16th positions: heard, or 5%+ at level 12 | loudness drums, bass, other, vocals | sound starts drums, vocals | whole mix loudness")
for s in range(a, b, 5):
    w = slice(s * FPS, (s + 5) * FPS); k = (fr >= s * FPS) & (fr < (s + 5) * FPS)
    sure = lambda p: int(((p[w][1:-1] >= 0.5) & (p[w][1:-1] >= p[w][:-2]) & (p[w][1:-1] > p[w][2:])).sum())
    on = lambda f: int((np.diff(f[w].astype(int)) == 1).sum())
    print(f"{s:4d}-{s + 5:<3d} | {sure(probs[3]):3d} {sure(probs[8]):3d} {sure(probs[12]):3d} {sure(probs[19]):3d} | {heard[k].mean():4.0%} {(heard[k] | (bars.near(probs[12], fr)[k] >= 0.05)).mean():4.0%} of {k.sum():3d} | "
          + " ".join(f"{loud[w, j].mean():5.2f}" for j in range(4)) + f" | {on(flags[:, 0]):3d} {on(flags[:, 3]):3d} | {float(mel[w].mean()):6.2f}")
