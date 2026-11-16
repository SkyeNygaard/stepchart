"""Does a timing model hear anything but the drums? Here the drums are REALLY removed: the separator's own drum-free
audio (bass + other + vocals), not drums turned down inside the spectrogram (drumless.py). A model trained with
spectrogram masking could have learned to read the mask's fingerprints; this audio has none.
Control column "parts added back": all four separated parts summed, through the same route - if that scores like the
whole song, the route itself changes nothing and any drop is the drums.
  python drumfree.py kunta <cpu|mps> <model> [model ...]
  python drumfree.py bench <cpu|mps> <max songs> <model> [model ...]   (drum-free spectrograms cached in data/hear/drumfree)"""
import sys, json, pathlib, subprocess, hashlib, numpy as np, torch
sys.path.insert(0, "src"); sys.path.insert(0, str(pathlib.Path(__file__).parent))
from place import index, usable, song_inputs, onset_frames, peaks, prf, STYLES
from place3 import load_model, predict3, condition, PACK_INDEX
from prep import decode, logmel
from drumless import without, stems_of
_m = {}

def real(path, dev):
    """(all four parts added back, everything but the drums): log-mel spectrograms [frames, 80] like prep.logmel(decode(path))."""
    import torchaudio
    from demucs.apply import apply_model
    if "dm" not in _m:
        from demucs.pretrained import get_model
        _m["dm"] = get_model("htdemucs").to(dev).eval()
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "2", "-ar", "44100", "-f", "f32le", "-"], capture_output=True).stdout
    wav = torch.from_numpy(np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).T.copy()); ref = wav.mean(0); m, sd = ref.mean(), ref.std() + 1e-8
    with torch.inference_mode():
        src = apply_model(_m["dm"], ((wav - m) / sd)[None].to(dev), device=dev, split=True, overlap=0.1, shifts=0, progress=False)[0].cpu()
    back = lambda x: logmel(torchaudio.functional.resample(x.mean(0) * sd + m, 44100, 32000).numpy())
    return back(src.sum(0)), back(src[1:].sum(0))

def fit(mel, T):
    mel = np.asarray(mel, np.float32)[:T]; return np.concatenate([mel, np.repeat(mel[-1:], T - len(mel), 0)])

if __name__ == "__main__":
    kind, dev, names = sys.argv[1], torch.device(sys.argv[2]), sys.argv[3 + (sys.argv[1] == "bench"):]
    models = {n: load_model(n, dev) for n in names}
    if kind == "kunta":
        from beats import track_steps
        from nets import drive, torch_runner
        from place import beat_features, NBEAT
        meta = json.load(open("runs/meta.json")); path = "Music/Kendrick Lamar -To Pimp a Butterfly (2015) [WEB]/03. King Kunta.mp3"
        mel = np.asarray(logmel(decode(path)), np.float32); T = len(mel); back, free = (fit(x, T) for x in real(path, dev)); st = stems_of({"id": "-", "audio": path})
        logits, beats, downs = drive(track_steps(decode(path, 22050)), torch_runner(dev)); bf = beat_features(logits, beats, T); bf[:, NBEAT:] = 1.0
        V = {"whole song": mel, "parts added back": back, "drums really removed": free, "drums turned down in the spectrogram": without(mel, st)}
        sure = lambda x, s: int(((x[s * 100 + 1:(s + 5) * 100 - 1] >= 0.5) & (x[s * 100 + 1:(s + 5) * 100 - 1] >= x[s * 100:(s + 5) * 100 - 2]) & (x[s * 100 + 1:(s + 5) * 100 - 1] > x[s * 100 + 2:(s + 5) * 100])).sum())
        print("King Kunta, level 12, moments the timing model is sure of per 5 s:", " | ".join(V))
        for n, (model, ck) in models.items():
            P = {k: predict3(model, v, bf, 2, STYLES["ddr_ac"], dev, PACK_INDEX.get(meta.get("pack"), 0), 12) for k, v in V.items()}
            print(f" model {n}"); [print(f"  {s}-{s + 5}: " + " | ".join(f"{sure(p, s):3d}" for p in P.values())) for s in range(100, 160, 5)]
            print("  really removed against turned down, agreement (-1..1):", round(float(np.corrcoef(P["drums really removed"], P["drums turned down in the spectrogram"])[0, 1]), 3))
    else:
        out = pathlib.Path("data/hear/drumfree"); out.mkdir(parents=True, exist_ok=True)
        songs = [s for s in index() if s["split"] == "test" and usable(s) and s["style"] == "ddr_ac" and stems_of(s) is not None][:int(sys.argv[3])]
        R = {n: {} for n in names}
        for i, s in enumerate(songs):
            mel, beat = song_inputs(s); mel = np.asarray(mel, np.float32); T = len(mel); f = out / f"{s['id']}.npz"
            if not f.exists():
                b, fr = real(s["audio"], dev); np.savez(f, back=b, free=fr)
            z = np.load(f); V = {"whole song": mel, "parts added back": fit(z["back"], T), "drums really removed": fit(z["free"], T), "drums turned down in the spectrogram": without(mel, stems_of(s))}
            for n, (model, ck) in models.items():
                for c in s["charts"]:
                    if c["slot"] > 4 or c["is_step"].sum() < 30: continue
                    pack, meter, _ = condition(s, c, "level", ck.get("level_key", "meter")); ref = onset_frames(s, c)
                    for name, m in V.items():
                        prob = predict3(model, m, beat, c["slot"], STYLES[s["style"]], dev, pack, meter); R[n].setdefault(name, []).append((prf(ref, peaks(prob, count=len(ref))[0])[2], float(prob.sum()) / len(ref) / 1.5))
            print(i + 1, "of", len(songs), flush=True, file=sys.stderr)
        print(f"{len(songs)} test songs. Overlap of each model's steps with the human chart (same number of steps as the human) | steps it expects per human step")
        for n in names:
            print(f" model {n}"); [print(f"  {name:38s} {np.mean([x[0] for x in v]):.3f} | {np.median([x[1] for x in v]):.2f}   ({len(v)} charts)") for name, v in R[n].items()]
