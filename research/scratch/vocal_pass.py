"""Does the timing model hear a bare vocal? Separate a song, give the model one part alone (same beats as the full mix),
count the moments it is sure of, five seconds at a time. python vocal_pass.py <audio> <out.npz> [from] [to]"""
import sys, json, subprocess, numpy as np, torch, torchaudio
sys.path.insert(0, "src")
from prep import decode, logmel
from beats import track_steps
from nets import drive, torch_runner
from place import beat_features, STYLES, FPS, NBEAT
from place3 import predict_steps, PACK_INDEX, load_model as load_placer
from arrows import load_model as load_arrows
from demucs.pretrained import get_model
from demucs.apply import apply_model
path, out = sys.argv[1], sys.argv[2]; a, b = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (90, 185)
meta = json.load(open("runs/meta.json")); dev = torch.device("mps")
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "2", "-ar", "44100", "-f", "f32le", "-"], capture_output=True).stdout
wav = torch.from_numpy(np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).T.copy()); ref = wav.mean(0); x = (wav - ref.mean()) / (ref.std() + 1e-8)
dm = get_model("htdemucs").to(dev).eval()
with torch.inference_mode():
    src = apply_model(dm, x[None].to(dev), device=dev, split=True, overlap=0.1, shifts=0, progress=False)[0].cpu() * ref.std() + ref.mean()   # drums, bass, other, vocals
del dm; torch.mps.empty_cache()
to32 = lambda w: torchaudio.functional.resample(w.mean(0), 44100, 32000).numpy().astype(np.float32)
mels = {"mix": logmel(decode(path)), "vocals": logmel(to32(src[3])), "no drums": logmel(to32(src[1:].sum(0))), "drums": logmel(to32(src[0]))}
T = min(len(m) for m in mels.values()); mels = {k: m[:T] for k, m in mels.items()}
placer, arrow = load_placer(meta["placer"], dev)[0], load_arrows(meta["arrows"], dev)
def gen():
    logits, beats, downs = yield from track_steps(decode(path, 22050)); bf = beat_features(logits, beats, T); bf[:, NBEAT:] = 1.0; P = {}
    for name, m in mels.items():
        for lv in (3, 8, 12, 19):
            P[f"{name}|{lv}"] = yield from predict_steps(m, bf, int(meta["level_slots"][str(lv)]), STYLES["ddr_ac"], pack=PACK_INDEX.get(meta.get("pack"), 0), meter=lv)
    return P
P = drive(gen(), torch_runner(dev, placer, arrow)); np.savez(out, **{k.replace("|", "_").replace(" ", ""): v for k, v in P.items()})
sure = lambda p, s: int(((p[s * FPS + 1:(s + 5) * FPS - 1] >= 0.5) & (p[s * FPS + 1:(s + 5) * FPS - 1] >= p[s * FPS:(s + 5) * FPS - 2]) & (p[s * FPS + 1:(s + 5) * FPS - 1] > p[s * FPS + 2:(s + 5) * FPS])).sum())
print("moments the timing model is sure of (50%+), per 5 s, at level 3 / 8 / 12 / 19, hearing:   " + "   |   ".join(f"{k:^15s}" for k in mels))
for s in range(a, b, 5):
    print(f"{s:4d}-{s + 5:<3d} " + " | ".join(" ".join(f"{sure(P[f'{k}|{lv}'], s):3d}" for lv in (3, 8, 12, 19)) for k in mels))
