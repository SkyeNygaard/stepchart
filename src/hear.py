"""Richer descriptions of the sound than the loudness spectrogram, for the "can the model hear more?" investigation.

  python src/hear.py <kind> [device] [val,test | train,val,test]

kinds (each saved as data/hear/<kind>/<song id>.npy, float16, one row per frame):
  hpss     100 frames/s, 42 numbers: the spectrogram split into its percussive and its tonal part (20 bands each, by
           median filtering - no learning), plus how fast each part is rising
  rhythm    50 frames/s, 64 numbers: the beat tracker's internal state (we normally use only its two final outputs)
  whisper   50 frames/s, 64 numbers: what a speech-recognition network's listening half makes of the audio (voices, syllables)
  stems    100 frames/s, 88 numbers: the song separated into drums / bass / other / vocals by Demucs, each as 20 bands
           plus its loudness and how fast it is rising
  tonal    100 frames/s, 30 numbers: pitch-aware curves from a one-band-per-semitone spectrogram (no learning)

rhythm and whisper are 512 numbers per frame originally; they are reduced to the 64 directions that vary most,
found on the first 40 songs (PCA), so the files stay small.
"""
import os, pathlib, pickle, subprocess, sys
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np, torch
from prep import decode

OUT = pathlib.Path("data/hear")


def bands20(logmel40_or_80):
    x = np.asarray(logmel40_or_80, dtype=np.float32)
    return x.reshape(len(x), 20, -1).mean(2)


def rise(x):
    """How fast the sound is getting louder, summed over bands (the onset curve of this part of the sound)."""
    return np.concatenate([[0], np.maximum(x[1:] - x[:-1], 0).sum(1)])[:, None]


def hpss(s):
    import librosa
    mel = np.load(f"data/feat/{s['id']}.npy").astype(np.float32)
    mag = np.exp(mel).T                                            # [80, T] magnitudes
    harm, perc = librosa.decompose.hpss(mag, kernel_size=(17, 9), margin=1.0)
    lh, lp = np.log(harm.T + 1e-4), np.log(perc.T + 1e-4)
    return np.concatenate([(bands20(lp) - 2.1) / 2, (bands20(lh) - 2.1) / 2, rise(lp) / 20, rise(lh) / 20], 1)


def tonal(s):
    """Pitch-aware description (no learning): a constant-Q spectrogram has one band per semitone, so a melody note that
    changes pitch without getting louder still shows up as energy moving between bands. 100 frames/s, 30 numbers:
    rising energy in low / middle / high pitch ranges, a vibrato-tolerant onset curve, how fast the harmony changes,
    how fast the pitch-class mix changes, the 12 pitch classes, and how fast each of them is rising."""
    import librosa
    y = decode(s["audio"], 22050)
    C = np.abs(librosa.cqt(y, sr=22050, hop_length=256, n_bins=84, bins_per_octave=12))
    L = np.log(C + 1e-3)
    flux = np.maximum(np.diff(L, axis=1, prepend=L[:, :1]), 0)
    chroma = librosa.feature.chroma_cqt(C=C, sr=22050, hop_length=256)
    tonnetz = librosa.feature.tonnetz(chroma=chroma)
    cols = [flux[:28].sum(0) / 10, flux[28:56].sum(0) / 10, flux[56:].sum(0) / 10,
            librosa.onset.onset_strength(S=L, sr=22050, hop_length=256, lag=2, max_size=3) / 5,
            np.linalg.norm(np.diff(tonnetz, axis=1, prepend=tonnetz[:, :1]), axis=0) * 5,
            np.abs(np.diff(chroma, axis=1, prepend=chroma[:, :1])).sum(0)]
    x = np.concatenate([np.stack(cols, 1), chroma.T, np.maximum(np.diff(chroma, axis=1, prepend=chroma[:, :1]), 0).T * 5], 1)
    t_src = np.arange(len(x)) * 256 / 22050                              # resample from 86 to 100 frames per second
    t_dst = np.arange(int(len(y) / 22050 * 100) + 1) / 100
    return np.stack([np.interp(t_dst, t_src, x[:, j]) for j in range(x.shape[1])], 1)


_m = {}


def rhythm(s, dev):
    if "bt" not in _m:
        from beat_this.inference import Audio2Frames
        _m["bt"] = Audio2Frames(checkpoint_path="final0", device=dev)
        _m["bt"].model.transformer_blocks.register_forward_hook(lambda mod, inp, out: _m.__setitem__("h", out))
    a2f = _m["bt"]
    spect = a2f.signal2spect(decode(s["audio"], 22050), 22050)
    hs = []
    with torch.inference_mode():
        for a in range(0, len(spect), 1500):                        # 30 s pieces; state at piece edges is slightly worse
            piece = spect[a:a + 1500]
            if len(piece) < 16:
                break
            a2f.model(piece[None]); hs.append(_m["h"][0].float().cpu().numpy())
    return np.concatenate(hs)


def whisper(s, dev):
    if "wh" not in _m:
        from transformers import WhisperFeatureExtractor, WhisperModel
        _m["fe"] = WhisperFeatureExtractor.from_pretrained("openai/whisper-base")
        _m["wh"] = WhisperModel.from_pretrained("openai/whisper-base").encoder.to(dev).eval()
    wav = decode(s["audio"], 16000)
    out, hop, win, edge = [], 25 * 16000, 30 * 16000, 125              # 30 s windows every 25 s; drop 2.5 s (125 frames) at joins
    starts = list(range(0, max(len(wav) - 5 * 16000, 1), hop))
    with torch.inference_mode():
        for i, a in enumerate(starts):
            feats = _m["fe"](wav[a:a + win], sampling_rate=16000, return_tensors="pt").input_features.to(dev)
            hid = _m["wh"](feats, output_hidden_states=True).hidden_states
            h = torch.stack(hid[-3:]).mean(0)[0].float().cpu().numpy()   # [1500, 512], 50 frames/s
            lo = 0 if i == 0 else edge
            hi = 1500 if i == len(starts) - 1 else 1500 - edge
            out.append(h[lo:hi])
    return np.concatenate(out)[: int(len(wav) / 16000 * 50) + 1]


def stems(s, dev):
    import torchaudio
    if "dm" not in _m:
        from demucs.pretrained import get_model
        _m["dm"] = get_model("htdemucs").to(dev).eval()
        _m["mel"] = torchaudio.transforms.MelSpectrogram(44100, n_fft=2048, hop_length=441, n_mels=40, f_min=30, f_max=16000, power=1)
    from demucs.apply import apply_model
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", s["audio"], "-vn", "-ac", "2", "-ar", "44100", "-f", "f32le", "-"], capture_output=True).stdout
    wav = torch.from_numpy(np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).T.copy())
    ref = wav.mean(0)
    x = (wav - ref.mean()) / (ref.std() + 1e-8)
    with torch.inference_mode():
        src = apply_model(_m["dm"], x[None].to(dev), device=dev, split=True, overlap=0.1, shifts=0, progress=False)[0].cpu()   # [4 stems, 2, N]
        parts = []
        for k in range(4):                                             # drums, bass, other, vocals
            lm = torch.log(_m["mel"](src[k].mean(0)) + 1e-4).T.numpy()
            parts += [(bands20(lm) + 4) / 3, lm.mean(1, keepdims=True) / 3 + 1.3, rise(lm) / 10]
    return np.concatenate(parts, 1)


if __name__ == "__main__":
    kind = sys.argv[1]
    dev = sys.argv[2] if len(sys.argv) > 2 else "cpu"
    splits = (sys.argv[3] if len(sys.argv) > 3 else "val,test").split(",")
    torch.set_num_threads(6)
    S = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] in splits and s["lag_z"] >= 2.5 and abs(s["lag"]) <= 7 and s.get("q", 1) > 0]
    out = OUT / kind; out.mkdir(parents=True, exist_ok=True)
    fn = {"hpss": hpss, "tonal": tonal, "rhythm": lambda s: rhythm(s, dev), "whisper": lambda s: whisper(s, dev), "stems": lambda s: stems(s, dev)}[kind]
    basis = out / "_pca.npz"
    raw = {}
    todo = [s for s in S if not (out / f"{s['id']}.npy").exists()]
    if len(sys.argv) > 4:                                              # "k/n": this process takes every n-th song, starting at k
        k, n = map(int, sys.argv[4].split("/")); todo = todo[k::n]
    print(kind, len(todo), "songs to do on", dev, flush=True)
    for i, s in enumerate(todo):
        try:
            x = fn(s)
        except Exception as e:
            print("FAILED", s["id"], repr(e)[:150], flush=True)
            continue
        if kind in ("rhythm", "whisper"):
            if not basis.exists():                                     # collect 40 songs, then find the 64 main directions
                raw[s["id"]] = x
                if len(raw) == min(40, len(todo)):
                    sample = np.concatenate([v[::3] for v in raw.values()]).astype(np.float32)
                    mean = sample.mean(0)
                    _, sv, vt = np.linalg.svd(sample - mean, full_matrices=False)
                    np.savez(basis, mean=mean, comp=vt[:64], scale=sv[:64] / np.sqrt(len(sample)))
                    print(f"  64 of 512 directions keep {(sv[:64] ** 2).sum() / (sv ** 2).sum():.0%} of the variation", flush=True)
                    b = np.load(basis)
                    for sid, v in raw.items():
                        np.save(out / f"{sid}.npy", ((v - b["mean"]) @ b["comp"].T / b["scale"]).astype(np.float16))
                    raw = {}
                continue
            b = np.load(basis)
            x = (x - b["mean"]) @ b["comp"].T / b["scale"]
        np.save(out / f"{s['id']}.npy", x.astype(np.float16))
        if i % 50 == 0:
            print(" ", i, flush=True)
    print("done", kind, flush=True)
