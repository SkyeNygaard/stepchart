"""Turn every downloaded song into (a) a spectrogram file and (b) a JSON file listing its 4-panel charts.
Usage: python src/prep.py            (all packs; skips songs already done)
Outputs: data/feat/<pack>_<n>.npy   log-mel spectrogram, 100 frames per second, 80 bands, float16
         data/charts/<pack>_<n>.json  song info + every dance-single chart as [time_sec, beat, "1020"] rows
Row characters per panel (Left, Down, Up, Right): 0 nothing, 1 tap, 2 start of a hold, 3 end of a hold."""
import json, pathlib, re, subprocess, sys, warnings
from multiprocessing import Pool
import numpy as np

warnings.filterwarnings("ignore")
SR, HOP, NMEL = 32000, 320, 80
ROOT = pathlib.Path("data")
AUDIO_EXT = {".ogg", ".mp3", ".wav", ".oga", ".m4a", ".flac", ".opus"}
SLOTS = {"beginner": 0, "easy": 1, "medium": 2, "hard": 3, "challenge": 4, "edit": 5}



def decode(path, sr=SR):
    """Any audio file -> mono float32 at 32 kHz (or the rate asked for), via ffmpeg."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def mel_bank(sr, n_fft, n_mels, f_min, f_max, slaney=False):
    """Triangular mel filters [n_fft//2+1, n_mels], as torchaudio.functional.melscale_fbanks (norm=None, htk or slaney scale)."""
    if slaney:
        to_mel = lambda f: np.where(f >= 1000, 15 + np.log(np.maximum(f, 1e-9) / 1000) / (np.log(6.4) / 27), 3 * f / 200)
        to_hz = lambda m: np.where(m >= 15, 1000 * np.exp(np.log(6.4) / 27 * (m - 15)), 200 * m / 3)
    else:
        to_mel, to_hz = lambda f: 2595 * np.log10(1 + f / 700), lambda m: 700 * (10 ** (m / 2595) - 1)
    f = to_hz(np.linspace(to_mel(np.float64(f_min)), to_mel(np.float64(f_max)), n_mels + 2))
    slope = f[None, :] - np.linspace(0, sr // 2, n_fft // 2 + 1)[:, None]
    return np.maximum(0, np.minimum(-slope[:, :-2] / np.diff(f)[:-1], slope[:, 2:] / np.diff(f)[1:]))


def mel_magnitude(wav, sr, n_fft, hop, n_mels, f_min, f_max, slaney=False, scale=1.0):
    """Mel-filtered STFT magnitude [frames, n_mels], as torchaudio.transforms.MelSpectrogram(power=1): periodic Hann
    window, centred frames with reflect padding. Plain numpy, so it also runs in the browser (Pyodide)."""
    bank = mel_bank(sr, n_fft, n_mels, f_min, f_max, slaney).astype(np.float32)
    x = np.pad(np.asarray(wav, np.float32), n_fft // 2, mode="reflect")
    win = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(n_fft) / n_fft)).astype(np.float32) * scale
    frames = np.lib.stride_tricks.as_strided(x, (1 + (len(x) - n_fft) // hop, n_fft), (hop * 4, 4), writeable=False)   # every hop-th
    # window, made directly: a view of every window first is too big to describe in the browser's 32-bit memory
    return np.concatenate([np.abs(np.fft.rfft(frames[a:a + 2048] * win)).astype(np.float32) @ bank    # a block at a time:
                           for a in range(0, len(frames), 2048)])                                        # bounded memory


def logmel(wav):
    """mono float32 at 32 kHz -> log-mel spectrogram [frames, 80] float16, 100 frames per second."""
    return np.log(mel_magnitude(wav, SR, 1024, HOP, NMEL, 30, 16000) + 1e-4).astype(np.float16)


def read_charts(path):
    import simfile
    from simfile.notes import NoteData, NoteType
    from simfile.timing import TimingData
    from simfile.timing.engine import TimingEngine
    sf = simfile.open(str(path), strict=False)
    code = {NoteType.TAP: "1", NoteType.HOLD_HEAD: "2", NoteType.ROLL_HEAD: "2", NoteType.TAIL: "3"}
    charts = []
    for ch in sf.charts:
        if (ch.stepstype or "").strip().lower() != "dance-single":
            continue
        try:
            td = TimingData(sf, ch)
            eng = TimingEngine(td)
            rows = {}
            for note in NoteData(ch):
                c = code.get(note.note_type)
                if c is None or note.column > 3 or not eng.hittable(note.beat):
                    continue
                rows.setdefault(note.beat, ["0"] * 4)[note.column] = c
            out = [[round(float(eng.time_at(b)), 4), round(float(b), 4), "".join(r)] for b, r in sorted(rows.items())]
        except Exception as e:  # malformed chart: skip it, keep the rest of the song
            continue
        n_steps = sum(1 for r in out if "1" in r[2] or "2" in r[2])
        if n_steps < 30:
            continue
        bpms = sorted({round(float(v), 3) for _, v in td.bpms})
        charts.append({"slot": SLOTS.get((ch.difficulty or "edit").strip().lower(), 5),
                       "meter": int(ch.meter) if str(ch.meter or "").strip().isdigit() else -1,
                       "author": (ch.description or "").strip()[:40], "n_steps": n_steps, "rows": out,
                       "bpm_min": bpms[0], "bpm_max": bpms[-1], "n_bpm_changes": len(td.bpms) - 1, "n_stops": len(td.stops)})
    return sf, charts


def one(job):
    sid, style, pid, folder = job
    out_json = ROOT / "charts" / f"{sid}.json"
    if out_json.exists() and (ROOT / "feat" / f"{sid}.npy").exists():
        return "skip"
    files = list(folder.iterdir())
    chart_files = sorted((f for f in files if f.suffix.lower() in {".ssc", ".sm"}), key=lambda f: f.suffix.lower() != ".ssc")
    audio = [f for f in files if f.suffix.lower() in AUDIO_EXT]
    if not chart_files or not audio:
        return "no chart or audio"
    try:
        sf, charts = read_charts(chart_files[0])
    except Exception as e:
        return f"parse error"
    if not charts:
        return "no dance-single chart"
    want = pathlib.PurePosixPath((sf.music or "").replace("\\", "/")).name.lower()
    music = next((f for f in audio if f.name.lower() == want), max(audio, key=lambda f: f.stat().st_size))
    wav = decode(music)
    if len(wav) < SR * 20 or len(wav) > SR * 600:
        return "audio too short/long or unreadable"
    np.save(ROOT / "feat" / f"{sid}.npy", logmel(wav))
    norm = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower())
    out_json.write_text(json.dumps({
        "id": sid, "pack": pid, "style": style, "folder": str(folder), "audio": str(music), "audio_ext": music.suffix.lower(),
        "title": sf.title, "artist": sf.artist, "key": norm(sf.title) + norm(sf.subtitle) + "|" + norm(sf.artist),
        "seconds": round(len(wav) / SR, 2), "charts": charts}))
    return "ok"


if __name__ == "__main__":
    for d in ("feat", "charts"):
        (ROOT / d).mkdir(exist_ok=True)
    jobs = []
    for pack in sorted((ROOT / "raw").iterdir()):
        if not (pack / ".done").exists():
            continue
        style = (pack / ".done").read_text()
        for i, folder in enumerate(sorted(p for p in pack.iterdir() if p.is_dir())):
            jobs.append((f"{pack.name}_{i:04d}", style, int(pack.name), folder))
    if len(sys.argv) > 1:
        jobs = jobs[: int(sys.argv[1])]
    from collections import Counter
    with Pool(8) as pool:
        res = Counter(pool.imap_unordered(one, jobs, chunksize=4))
    print(len(jobs), "song folders:", dict(res))
