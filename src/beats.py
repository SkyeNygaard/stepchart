"""Run the pretrained "Beat This!" beat tracker over every song and save what it hears.
Output: data/beats/<song id>.npz with
  logits   [frames, 2] float16 at 50 frames/second: how beat-like / bar-start-like each moment sounds
  beats, downbeats   times in seconds of the beats and bar starts it settles on
The same function (track) is used on brand-new songs at generation time, so training and use see identical inputs."""
import json, os, pathlib, sys
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
import functools
from concurrent.futures import ProcessPoolExecutor
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from prep import decode, mel_magnitude, SR

_run = None


def track_steps(wav):
    """Generator (nets.drive): wav mono float32 at 22.05 kHz -> (logits [frames,2] at 50 fps, beat times, downbeat times).
    Numpy copy of beat_this's Audio2Beats(dbn=False): its spectrogram, 30 s chunks overlapping by 6 frames (each frame
    taken from the earliest chunk that has it away from its edges), and its "minimal" peak picking."""
    spect = np.log1p(1000 * mel_magnitude(wav, 22050, 1024, 441, 128, 30, 11000, slaney=True, scale=1024 ** -0.5))
    T, C, E = len(spect), 1500, 6
    starts = np.arange(-E, T - E, C - 2 * E)
    if T > C - 2 * E:
        starts[-1] = T - (C - E)
    logits = np.full((T, 2), -1000.0, np.float32)
    for a in starts[::-1]:
        chunk = np.pad(spect[max(a, 0):min(a + C, T)], ((max(0, -a), max(0, min(E, a + C - T))), (0, 0)))
        out = (yield "beats", {"spect": chunk[None].astype(np.float32)})[0][0]
        logits[a + E:a + C - E] = out[E:len(out) - E]

    def times(x):                                               # maxima within +-70 ms with a logit above 0; peaks at most a
        mx = np.lib.stride_tricks.sliding_window_view(np.pad(x, 3, constant_values=-np.inf), 7).max(1)   # frame apart merge
        out, p, c = [], None, 1                                 # into their running mean (beat_this deduplicate_peaks)
        for q in np.flatnonzero((x == mx) & (x > 0)):
            if p is not None and q - p <= 1:
                c += 1; p += (q - p) / c
            else:
                if p is not None:
                    out.append(p)
                p, c = float(q), 1
        return np.array(out + ([p] if p is not None else [])) / 50
    beats, downs = times(logits[:, 0]), times(logits[:, 1])
    if len(beats):                                              # bar starts move to the nearest beat
        downs = np.unique(beats[np.abs(beats[None, :] - downs[:, None]).argmin(1)]) if len(downs) else downs
    return logits.astype(np.float16), beats, downs


def track(wav, device="mps"):
    """track_steps with the PyTorch beat tracker on this computer."""
    global _run
    if _run is None:
        import torch
        from nets import torch_runner
        _run = torch_runner(torch.device(device))
    from nets import drive
    return drive(track_steps(wav), _run)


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
