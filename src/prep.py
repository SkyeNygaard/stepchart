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
_mel = None


def decode(path, sr=SR):
    """Any audio file -> mono float32 at 32 kHz (or the rate asked for), via ffmpeg."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def logmel(wav):
    global _mel
    import torch, torchaudio
    if _mel is None:
        torch.set_num_threads(1)
        _mel = torchaudio.transforms.MelSpectrogram(SR, n_fft=1024, hop_length=HOP, n_mels=NMEL, f_min=30, f_max=16000, power=1)
    with torch.no_grad():
        return torch.log(_mel(torch.from_numpy(wav.copy())) + 1e-4).T.numpy().astype(np.float16)   # [frames, 80]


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
