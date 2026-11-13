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
from arrows import write_arrows_many, step_audio, load_model as load_arrows
from chart import tempo_map, quantize, chart_rows, sm_text, onset_strength, rhythm_class, sync_check, TICKS, SLOT_NAMES

GRID_STEP = [1.0, 0.5, 0.25, 0.25, 0.25]      # coarsest note spacing per difficulty, read off official DDR charts
                                               # (Beginner 99% quarter notes, Easy 99.5% quarter+8th, 16ths from Medium up)


def density_factor(t, score, target, lo=0.3, hi=2.0):
    """How far to move the cut-off so a chart lands at `target` steps per second.
    t: candidate step times; score: each candidate's strength divided by the calibrated cut-off for its rhythm kind
    (1.0 = exactly at the cut-off). Returns the factor f: candidates with score >= f are kept. f is the score of the
    k-th strongest candidate inside the stretch of the song the model already considers chart-worthy, k = target x that
    stretch, bounded to [lo, hi] so a sparse song is never padded with steps the model finds very unlikely."""
    base = t[score >= 1.0]
    if len(base) < 8:
        base = t[score >= lo]
    if len(base) < 8:
        return 1.0, (t >= 0)
    inside = (t >= base[0]) & (t <= base[-1])
    k = int(round(target * max(base[-1] - base[0], 10.0)))
    ranked = np.sort(score[inside])[::-1]
    f = float(np.clip(ranked[k - 1], lo, hi)) if 0 < k <= len(ranked) else lo
    return f, inside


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
    """levels: which level numbers to write a chart for (v3 timing models; default in runs/meta.json is every level 1-19).
    slots, density: for older timing models - which of the five named difficulties, and a multiplier on typical density."""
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
    by_level = isinstance(placer, Placer3)
    pack = PACK_INDEX.get(meta.get("pack"), 0) if by_level else 0
    # what to write: (named difficulty 0-4, level number or None)
    wanted = [(int(meta["level_slots"][str(lv)]), int(lv)) for lv in (levels or meta["levels"])] if by_level else [(sl, None) for sl in slots]
    # 1. timing: where the steps go, for every chart wanted
    hamming = np.hamming(5) / np.hamming(5).sum()
    picked = []                                                   # (slot, level, tick positions, smoothed probability curve)
    for slot, level in wanted:
        if by_level:                                            # ask for a level number in the style of one game release
            prob = predict3(placer, mel, bf, slot, STYLES[style], dev, pack=pack, meter=level, nps=meta["level_nps"][str(level)] * density)
        else:                                                   # older models: ask for a typical number of steps per second
            prob = predict(placer, mel, bf, slot, STYLES[style], meta["nps"][style][slot] * density, dev)
        idx, strength = peaks(prob, 0.02)
        # separate bars for on-beat, off-beat and finer steps, so the mix of rhythms matches human charts of this difficulty
        score = strength / np.array(meta["class_thresholds"][str(slot)])[rhythm_class(grid.beat_at(idx / FPS))]
        keep = score >= 1.0
        if by_level:      # ... moved together, chart by chart, until the chart has the density typical of the level asked for
            f, inside = density_factor(idx / FPS, score, meta["level_nps"][str(level)] * density)
            keep = (score >= f) & (inside | keep)
        idx, strength = idx[keep], strength[keep]
        if len(idx) < 8:
            continue
        picked.append((slot, level, quantize(idx / FPS, strength, grid, step=GRID_STEP[slot], allow_triplets=slot >= 3), np.convolve(prob, hamming, "same")))
    # 1b. one song, one ladder: every level's steps are taken from the steps of the level above it (in human chart sets
    #     91-94% of an easier chart's steps reappear in the harder one). Going down from the hardest chart, a level keeps
    #     as many steps as it chose on its own, picked from the harder chart's steps by its own model's confidence there.
    if by_level and len(picked) > 1:
        picked.sort(key=lambda x: -x[1])
        for i in range(1, len(picked)):
            slot, level, own, sm = picked[i]
            above = picked[i - 1][2]
            unit = int(GRID_STEP[slot] * TICKS)
            fits = (above % unit == 0) | ((above % (TICKS // 3) == 0) if slot >= 3 else False)       # on this difficulty's grid
            fr = np.clip(np.round(grid.time_at(above / TICKS) * FPS).astype(int), 1, len(sm) - 2)
            conf = np.maximum(np.maximum(sm[fr - 1], sm[fr]), sm[fr + 1]) / np.array(meta["class_thresholds"][str(slot)])[rhythm_class(above / TICKS)]
            order = np.argsort(-np.where(fits, conf, -1.0))[: min(len(own), int(fits.sum()))]
            picked[i] = (slot, level, np.sort(above[order]), sm)
        picked.sort(key=lambda x: x[1])
    todo = []
    for slot, level, ticks, _ in picked:
        if len(ticks) < 8:
            continue
        b = ticks / TICKS
        t = grid.time_at(b)
        js, hs = meta.get("arrow_style", {}).get(str(slot), (0, 0))  # typical share of jumps and of holds for this difficulty
        todo.append(dict(t=t, beat=b, slot=slot, style=STYLES[style], nps=len(b) / max(t[-1] - t[0], 1.0), level=level,
                         audio=step_audio(mel, np.round(t * FPS).astype(int)), pack=pack, meter=level or 0, seed=seed,
                         sty=(10 * js, 10 * hs, 1) if js or hs else None))
    # 2. arrows, all charts in one pass. Arrows are sampled, and now and then a sample runs away into wall-to-wall jumps or
    #    holds (humans exceed 20% jumps in about 1 chart in 25, and 15% holds in about 1 in 12), or leaves out steps
    #    because both feet were held. Such charts are written again with jumps and holds made less likely.
    share = lambda steps, f: sum(1 for _, st, _ in steps if f(st)) / max(len(steps), 1)
    off = lambda c, steps: (share(steps, lambda st: sum(v > 0 for v in st) > 1) > 0.2 or share(steps, lambda st: 2 in st) > 0.15
                            or len(steps) < 0.97 * len(c["t"]))
    written = write_arrows_many(arrow, todo, dev, jump_bias=meta.get("jump_bias", 0.0))
    for attempt in (1, 2, 3):
        redo = [i for i, st in enumerate(written) if off(todo[i], st)]
        if not redo:
            break
        again = write_arrows_many(arrow, [dict(todo[i], seed=seed + attempt) for i in redo], dev,
                                  jump_bias=meta.get("jump_bias", 0.0) - 0.3 * attempt, hold_bias=-0.6 * attempt)
        for i, st in zip(redo, again):
            written[i] = st
    # 3. name the charts. A .sm file has five named difficulties; with one chart per level, the level in the middle of
    #    each difficulty's range takes the name and the others are stored as "Edit" charts.
    named = {}
    for c in todo:
        named.setdefault(c["slot"], []).append(c["level"])
    named = {sl: sorted(lv)[len(lv) // 2] for sl, lv in named.items()} if by_level else {}
    charts, summary = [], []
    for c, steps in zip(todo, written):
        meter = c["level"] or int(np.clip(round(np.polyval(meta["meter_fit"], math.log(c["nps"]))), 1, 19))
        is_named = not by_level or named[c["slot"]] == c["level"]
        charts.append((SLOT_NAMES[c["slot"]] if is_named else "Edit", meter, chart_rows(steps), "" if is_named else f"Level {meter}"))
        shift, sharp, _ = sync_check(mel, c["t"])               # independent check: do the written steps sit on the audio's onsets?
        summary.append({"difficulty": SLOT_NAMES[c["slot"]], "level": meter, "steps": len(steps), "steps_per_second": round(float(c["nps"]), 2),
                        "sync_shift_ms": 10 * shift, "sync_sharpness": round(sharp, 1),
                        "jumps": sum(1 for _, st, _ in steps if sum(v > 0 for v in st) > 1), "holds": sum(1 for _, st, _ in steps if 2 in st)})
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
    ap.add_argument("--levels", help="which levels to write, e.g. 3,6,9,12 (default: every level 1-19)")
    a = ap.parse_args()
    lv = [int(x) for x in a.levels.split(",")] if a.levels else None
    print(json.dumps(make(a.audio, a.title, a.artist, a.out, a.style, a.seed, density=a.density, levels=lv), indent=1))
