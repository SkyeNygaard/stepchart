"""Keep, per full song, what the tempo grid is built from and what it is judged by, so grids can be tried on the CPU
with no network running: the beat tracker's answer (logits, beats, downbeats), the spectrogram, and the timing network's
opinion at level 12 (it does not depend on the grid). -> runs/slip_cache/<file name>.npz
  python research/scratch/slip_cache.py <device> <audio> [<audio> ...]"""
import sys, json, pathlib, numpy as np, torch
sys.path.insert(0, "src")
from prep import decode, logmel
from nets import drive
import generate

dev, songs = torch.device(sys.argv[1]), sys.argv[2:]; meta = dict(json.load(open("runs/meta.json")), vocal_led=False); K = {}
_ps, _ts = generate.predict_steps, generate.track_steps
def predict_steps(mel_, bf, slot, style, pack=0, meter=0):
    p = yield from _ps(mel_, bf, slot, style, pack=pack, meter=meter); K["raw"] = np.asarray(p, np.float16); return p
def track_steps(*x, **kw):
    out = yield from _ts(*x, **kw); K["logits"], K["beats"], K["downs"] = (np.asarray(o) for o in out); return out
generate.predict_steps, generate.track_steps = predict_steps, track_steps
run = generate.fast_runner(meta, dev, generate.load_placer(meta["placer"], dev)[0], generate.load_arrows(meta["arrows"], dev)); out = pathlib.Path("runs/slip_cache"); out.mkdir(exist_ok=True)
for audio in songs:
    mel = logmel(decode(audio)); K.clear(); drive(generate.timing_steps(mel, decode(audio, 22050), "c", "", "x.ogg", meta, levels=[12]), run)
    np.savez_compressed(out / (pathlib.Path(audio).stem + ".npz"), mel=mel.astype(np.float16), **K); print("kept", pathlib.Path(audio).stem, len(mel), flush=True)
