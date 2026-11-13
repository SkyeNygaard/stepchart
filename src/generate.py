"""Song file in, StepMania song folder out (five difficulties, DDR style by default).

  python src/generate.py path/to/song.mp3 [--title T] [--artist A] [--out songs] [--style ddr_ac] [--seed 0]

Needs only runs/ (the two trained models and runs/meta.json), not the training data.
"""
import argparse, json, math, pathlib, re, shutil, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np, torch
from prep import decode, logmel, SR
from beats import track
from place import beat_features, predict, peaks, load_model as load_placer2, STYLES, FPS
from place3 import Placer3, predict3, PACK_INDEX, load_model as load_placer3
from arrows import write_arrows, step_audio, load_model as load_arrows
from chart import tempo_map, quantize, chart_rows, sm_text, onset_strength, rhythm_class, sync_check, TICKS, SLOT_NAMES

GRID_STEP = [1.0, 0.5, 0.25, 0.25, 0.25]      # coarsest note spacing per difficulty, read off official DDR charts
                                               # (Beginner 99% quarter notes, Easy 99.5% quarter+8th, 16ths from Medium up)


def load_placer(name, dev):
    """Either generation of timing model, by name. Returns (model, checkpoint info) like the loaders it wraps."""
    is3 = "n_packs" in torch.load(f"runs/{name}/best.pt", map_location="cpu")
    return (load_placer3 if is3 else load_placer2)(name, dev)


def tags(path):
    """(title, artist) from the file's own tags, falling back to a cleaned-up file name."""
    try:
        t = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags=title,artist", "-of", "json", str(path)],
                                      capture_output=True, text=True).stdout).get("format", {}).get("tags", {})
        t = {k.lower(): v for k, v in t.items()}
    except Exception:
        t = {}
    stem = re.sub(r"^\s*(\d{1,3}\s*[-._ ]\s*)+", "", pathlib.Path(path).stem.replace("_", " ")).strip() or pathlib.Path(path).stem
    title = re.sub(r"\(ID[:\s]*\d+\)", "", t.get("title") or stem).split(" // ")[0].strip(" *|-_~") or stem   # tidy web-download tags
    return title, (t.get("artist") or "Unknown artist").strip()


def make(path, title=None, artist=None, out="songs", style="ddr_ac", seed=0, slots=range(5), meta=None, models=None, dev=None, density=1.0, levels=None):
    """levels: the level number wanted for each of the five difficulties (v3 timing models only; default in runs/meta.json).
    density: for older timing models, a multiplier on the typical steps per second."""
    path = pathlib.Path(path)
    meta = meta or json.load(open("runs/meta.json"))
    dev = dev or torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    placer, arrow = models or (load_placer(meta["placer"], dev)[0], load_arrows(meta["arrows"], dev))
    tag_title, tag_artist = tags(path)
    clean = lambda x: re.sub(r"[;:#\\]", " ", x).strip()            # characters that have a meaning inside a .sm file
    title, artist = clean(title or tag_title), clean(artist or tag_artist)
    mel = logmel(decode(path))
    logits, beats, downs = track(decode(path, 22050), device=str(dev))
    grid, info = tempo_map(beats, downs, onset=onset_strength(mel))
    bf = beat_features(logits, beats, mel.shape[0])
    charts, summary = [], []
    for slot in slots:
        if isinstance(placer, Placer3):                         # ask for a level number in the style of one game release
            level = int((levels or meta["levels"])[slot])
            prob = predict3(placer, mel, bf, slot, STYLES[style], dev, pack=PACK_INDEX.get(meta.get("pack"), 0), meter=level)
        else:                                                   # older models: ask for a typical number of steps per second
            level = None
            prob = predict(placer, mel, bf, slot, STYLES[style], meta["nps"][style][slot] * density, dev)
        idx, strength = peaks(prob, 0.05)
        # separate bars for on-beat, off-beat and finer steps, so the mix of rhythms matches human charts of this difficulty
        bar = np.array(meta["class_thresholds"][str(slot)])[rhythm_class(grid.beat_at(idx / FPS))]
        idx, strength = idx[strength >= bar], strength[strength >= bar]
        if len(idx) < 8:
            continue
        ticks = quantize(idx / FPS, strength, grid, step=GRID_STEP[slot], allow_triplets=slot >= 3)
        b = ticks / TICKS
        t = grid.time_at(b)
        real_nps = len(b) / max(t[-1] - t[0], 1.0)
        # Arrows are sampled, and a sample can run away into wall-to-wall jumps (humans exceed 20% jumps in about 1 chart
        # in 25). If that happens, write the arrows again with jumps made less likely.
        aud = step_audio(mel, np.round(t * FPS).astype(int))
        for attempt in range(3):
            steps = write_arrows(arrow, t, b, slot, STYLES[style], real_nps, dev, seed=seed + attempt, audio=aud,
                                 jump_bias=meta.get("jump_bias", 0.0) - 0.3 * attempt,
                                 pack=PACK_INDEX.get(meta.get("pack"), 0) if level else 0, meter=level or 0)
            if sum(1 for _, st, _ in steps if sum(v > 0 for v in st) > 1) <= 0.2 * len(steps):
                break
        meter = level or int(np.clip(round(np.polyval(meta["meter_fit"], math.log(real_nps))), 1, 19))
        charts.append((slot, meter, chart_rows(steps)))
        shift, sharp, _ = sync_check(mel, t)                      # independent check: do the written steps sit on the audio's onsets?
        summary.append({"difficulty": SLOT_NAMES[slot], "level": meter, "steps": len(b), "steps_per_second": round(float(real_nps), 2),
                        "sync_shift_ms": 10 * shift, "sync_sharpness": round(sharp, 1),
                        "jumps": sum(1 for _, s, _ in steps if sum(v > 0 for v in s) > 1), "holds": sum(1 for _, s, _ in steps if 2 in s)})
    safe = re.sub(r"[^\w .,'()&!+-]", "_", title).strip() or "song"
    folder = pathlib.Path(out) / safe
    folder.mkdir(parents=True, exist_ok=True)
    # Always write Ogg Vorbis made from the same ffmpeg decode we analysed. MP3 players disagree by tens of milliseconds
    # about where an MP3 starts; with Ogg, what StepMania plays is exactly the timeline the chart was written against.
    music = safe + ".ogg"
    if path.suffix.lower() == ".ogg":
        shutil.copyfile(path, folder / music)
    else:
        import soundfile as sf
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "2", "-ar", "44100", "-f", "f32le", "-"], capture_output=True, check=True).stdout
        pcm = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)
        with sf.SoundFile(str(folder / music), "w", 44100, 2, format="OGG", subtype="VORBIS") as f:
            for a in range(0, len(pcm), 44100):                 # one second at a time (libsndfile dislikes huge Ogg writes)
                f.write(pcm[a:a + 44100])
    sample = float(grid.time_at(np.floor(grid.beat_at(mel.shape[0] / FPS * 0.35) / 4) * 4))
    (folder / (safe + ".sm")).write_text(sm_text(title, artist, music, grid, charts, preview_start=max(sample, 0)))
    import preview
    preview.write(folder)
    info.update({"title": title, "artist": artist, "folder": str(folder), "play": str(folder / "play.html"), "charts": summary,
                 "seconds": round(mel.shape[0] / FPS, 1), "models": [meta["placer"], meta["arrows"]]})
    (folder / "info.json").write_text(json.dumps(info, indent=1))
    return info


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--title"); ap.add_argument("--artist")
    ap.add_argument("--out", default="songs"); ap.add_argument("--style", default="ddr_ac", choices=list(STYLES))
    ap.add_argument("--seed", type=int, default=0, help="different seeds give different arrow patterns on the same steps")
    ap.add_argument("--density", type=float, default=1.0, help="older timing models: 1.2 asks for about 20%% more steps")
    ap.add_argument("--levels", help="five level numbers, Beginner to Challenge, e.g. 2,5,8,11,14")
    a = ap.parse_args()
    lv = [int(x) for x in a.levels.split(",")] if a.levels else None
    print(json.dumps(make(a.audio, a.title, a.artist, a.out, a.style, a.seed, density=a.density, levels=lv), indent=1))
