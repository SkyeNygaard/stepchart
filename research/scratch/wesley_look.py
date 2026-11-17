"""One full song, 5 s at a time: what the timing network alone expects (steps, at three levels), how far the mix is below
the song's typical level, how much of the stretch has no drums in it (quiet_drums.drum_free, if the song has separated
parts) and the vocal part's share of the loudness. To see what Wesley's Theory 3:00-3:30 is, before blaming a network.
  python research/scratch/wesley_look.py <timing model> <audio> <from s> <to s>"""
import sys, json, numpy as np, torch
sys.path[:0] = ["src", "research/scratch"]
from prep import decode, logmel
from beats import track_steps
from nets import drive, torch_runner
from place import beat_features, NBEAT, STYLES
from place3 import predict_steps, PACK_INDEX, load_model
from arrows import load_model as load_arrows
from drumless import stems_of
from quiet_drums import drum_free
import bars

name, path, a, b = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]); dev = torch.device("mps"); meta = json.load(open("runs/meta.json"))
mel = logmel(decode(path)); T = len(mel); st = stems_of({"id": "-", "audio": path}); LV = ((1, 5), (2, 9), (3, 12), (4, 15))
def gen():
    logits, beats, downs = yield from track_steps(decode(path, 22050)); bf = beat_features(logits, beats, T); bf[:, NBEAT:] = 1.0; out = []
    for slot, meter in LV: out.append((yield from predict_steps(mel, bf, slot, STYLES["ddr_ac"], pack=PACK_INDEX.get(meta.get("pack"), 0), meter=meter)))
    return out
P = drive(gen(), torch_runner(dev, load_model(name, dev)[0], load_arrows(meta["arrows"], dev))); low = bars.level_below(mel, T)
free = drum_free(st, mel) if st is not None else None
if st is not None:
    pw = np.stack([np.exp(2 * (3 * st[:, k * 22:k * 22 + 20].astype(np.float32) - 4)).sum(1) for k in range(4)]); voc = pw[3] / (pw.sum(0) + 1e-9)
print(f"{path.split('/')[-1]} ({T / 6000:.1f} min), timing network {name} alone. Whole song, steps expected a second at levels 5 / 9 / 12 / 15: " + " / ".join(f"{float(np.sum(p)) / 1.5 / (T / 100):.2f}" for p in P))
print("  seconds | steps expected in the 5 s at levels 5 / 9 / 12 / 15 | mix below its typical level, dB | drum-free share | vocals' share of loudness")
for s in range(a, b, 5):
    k = slice(s * 100, (s + 5) * 100)
    pk = lambda p, th: int(((p[k][1:-1] >= th) & (p[k][1:-1] >= p[k][:-2]) & (p[k][1:-1] > p[k][2:])).sum())      # moments it is sure of: peaks at th or more
    print(f"  {s:3d}-{s + 5:3d} | " + " ".join(f"{float(np.sum(p[k])) / 1.5:5.1f}" for p in P) + " | sure (0.5+) " + " ".join(f"{pk(p, 0.5):3d}" for p in P) + " | half sure (0.25+) " + " ".join(f"{pk(p, 0.25):3d}" for p in P) + f" | {low[k].mean():5.1f} | " + (f"{free[k].mean():4.0%} | {voc[k.start:k.stop].mean():4.0%}" if st is not None else "no separated parts"))
