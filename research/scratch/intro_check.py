"""Is the late start a learned habit? The timing model's curve with the true position-in-song, and told 'mid-song' throughout."""
import sys, json, glob, torch, numpy as np
sys.path.insert(0, "src")
import generate as G, bars
from prep import decode, logmel
from beats import track_steps
from nets import drive, torch_runner
from place import beat_features, STYLES, NBEAT, FPS
from place3 import predict_steps, PACK_INDEX
meta = json.load(open("runs/meta.json")); dev = torch.device("mps")
run = torch_runner(dev, G.load_placer(meta["placer"], dev)[0], G.load_arrows(meta["arrows"], dev))
pack = PACK_INDEX.get(meta.get("pack"), 0)
for pat in ("Music/**/*These Walls*", "Music/**/*Alright*", "Music/**/*2 Citiez*", "Music/**/* i.*"):
    hit = [p for p in glob.glob(pat, recursive=True) if p.lower().endswith((".mp3", ".flac", ".m4a"))]
    if not hit: print("not found", pat); continue
    path = hit[0]; mel = logmel(decode(path)); logits, beats, downs = drive(track_steps(decode(path, 22050)), run)
    bf = beat_features(logits, beats, mel.shape[0]); mid = bf.copy(); mid[:, NBEAT:] = 1.0
    on = G.onset_strength(mel); z = (on - on.mean()) / (on.std() + 1e-6); music = np.flatnonzero(z > 1.0)
    print(f"{path.split('/')[-1][:40]:40s} length {len(mel) / FPS:5.0f} s; clear sounds from {music[4] / FPS:.1f} s to {music[-5] / FPS:.1f} s")
    for level in (5, 19):
        for name, f in (("as now", bf), ("told mid-song", mid)):
            p = drive(predict_steps(mel, f, int(meta["level_slots"][str(level)]), STYLES["ddr_ac"], pack=pack, meter=level), run)
            near = bars.frame_curves(mel, p)[0]
            row = []
            for thr in (0.5, 0.2):
                s = np.flatnonzero(near >= thr); row.append(f"sure at {thr:.0%}: first {s[0] / FPS:5.1f} s, last {s[-1] / FPS:5.1f} s" if len(s) else f"never reaches {thr:.0%}")
            print(f"   level {level:2d}, {name:14s} {'; '.join(row)}; moments above 50% in the first 20 s: {(near[:2000] >= 0.5).sum() // 5}")
