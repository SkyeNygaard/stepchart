"""Run the pretrained "Beat This!" beat tracker over every song and save what it hears.
Output: data/beats/<song id>.npz with
  logits   [frames, 2] float16 at 50 frames/second: how beat-like / bar-start-like each moment sounds
  beats, downbeats   times in seconds of the beats and bar starts it settles on
The same function (track) is used on brand-new songs at generation time, so training and use see identical inputs."""
import json, os, pathlib, sys
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
import functools
from concurrent.futures import ProcessPoolExecutor
import numpy as np, torch
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from prep import decode, SR

_a2b = None


def track(wav, device="mps"):
    """wav: mono float32 at 22.05 kHz (decode(path, 22050)) -> (logits [frames,2] at 50 fps, beat times, downbeat times)."""
    global _a2b
    if _a2b is None:
        from beat_this.inference import Audio2Beats
        _a2b = Audio2Beats(checkpoint_path="final0", device=device, dbn=False)
    b, d = _a2b.spect2frames(_a2b.signal2spect(wav, 22050))
    beats, downs = _a2b.frames2beats(b, d)
    return torch.stack([b, d], 1).cpu().numpy().astype(np.float16), np.asarray(beats), np.asarray(downs)


if __name__ == "__main__":
    out = pathlib.Path("data/beats"); out.mkdir(exist_ok=True)
    import pickle
    todo = [s for s in pickle.load(open("data/index.pkl", "rb")) if not (out / (s["id"] + ".npz")).exists()]
    print(len(todo), "songs to track", flush=True)
    with ProcessPoolExecutor(6) as ex:     # decoding in separate processes keeps the GPU-driving thread free
        for a in range(0, len(todo), 24):   # 24 songs at a time: decoded audio waits in memory, so never queue it all
            chunk = todo[a:a + 24]
            for d, wav in zip(chunk, ex.map(functools.partial(decode, sr=22050), [d["audio"] for d in chunk])):
                try:
                    logits, beats, downs = track(wav, device=sys.argv[1] if len(sys.argv) > 1 else "mps")
                    np.savez(out / f"{d['id']}.npz", logits=logits, beats=beats, downbeats=downs)
                except Exception as e:
                    print("FAILED", d["id"], repr(e)[:200], flush=True)
            print(a + len(chunk), flush=True)
    print("done", flush=True)
