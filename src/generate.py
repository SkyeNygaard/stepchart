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
from chart import tempo_map, snap, chart_rows, sm_text, onset_strength, rhythm_class, sync_check, TICKS, SLOT_NAMES

# Largest share of a chart's steps that may land where nothing audibly starts, per difficulty. Measured on 900 well-made
# songs: human charters keep 91-93% of steps on an audible event however sparse the song is (88% Hard, 81% Challenge).
OFF_EVENT = [0.07, 0.07, 0.08, 0.12, 0.19]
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


def level_of(steps_per_second, meta):
    """The level (1-19) whose typical density is closest to this one."""
    table = np.array([meta["level_nps"][str(lv)] for lv in range(1, 20)])
    return int(np.argmin(np.abs(np.log(table) - np.log(max(steps_per_second, 1e-3))))) + 1


def pick(conf, heard, n, cap):
    """The n most confident candidates, of which at most cap x n may sit where nothing audibly starts."""
    order = np.argsort(-conf)
    ok = heard[order] | (np.cumsum(~heard[order]) <= int(cap * n))
    return order[ok][:n]


def audible(mel):
    """True for every 10 ms frame where something audibly starts within 20 ms: the onset curve of the mixed sound is half
    a standard deviation above its average. Human charts put 91-99% of their steps on such moments up to level 12."""
    f = onset_strength(mel)
    z = (f - f.mean()) / (f.std() + 1e-6) - 0.5
    return np.maximum.reduce([np.roll(z, d) for d in (-2, -1, 0, 1, 2)]) > 0


def with_memory(net, bar, wanted, probs, grid, beats, downs, mel, events, meta, style, honest, density):
    """Choose every level's steps one after another, each choice knowing the earlier ones (src/rhythm.py). Hardest level
    first; each easier level chooses among the steps of the level above it (in human chart sets 91-94% of an easier
    chart's steps reappear in the harder one) and starts where that one starts.
    probs: level -> the timing model's curve for that level. bar: difficulty -> the bias at which the chooser matches
    human charts best. The bias is then moved, per chart, until the chart has the density typical of its level - but
    (honest) never by adding steps where nothing audibly starts.
    Returns [(difficulty, level, positions in 48ths of a beat, smoothed curve)], hardest first."""
    import rhythm
    hamming, out, above, T = np.hamming(5) / np.hamming(5).sum(), [], None, len(events)
    for slot, level in sorted(wanted, key=lambda x: -x[1]):
        prob = probs[level]; sm = np.convolve(prob, hamming, "same")
        if above is None:                                       # candidates: the curve's peaks that can be written on the grid
            idx, st = peaks(prob, 0.02); tick = snap(idx / FPS, grid, GRID_STEP[slot])
            order = np.lexsort((-st, tick)); keep = np.sort(order[np.unique(tick[order], return_index=True)[1]])    # one per position: the strongest
            keep = keep[tick[keep] >= 0]; idx, st, tick = idx[keep], st[keep], tick[keep]
        else:                                                   # candidates: the steps of the level above that fit this difficulty's grid
            tick = above[(above % int(GRID_STEP[slot] * TICKS) == 0) | (slot >= 2)]
            idx = np.clip(np.round(grid.time_at(tick / TICKS) * FPS).astype(int), 1, T - 2)
            st = np.maximum(np.maximum(sm[idx - 1], sm[idx]), sm[idx + 1])
        if len(idx) < 8:
            continue
        X, off, bpos = rhythm.fixed(prob, idx, st, beats, downs, mel, slot, level, STYLES[style])
        heard = events[np.clip(np.round(grid.time_at(tick / TICKS) * FPS).astype(int), 0, T - 1)]
        run = lambda bias: rhythm.decode(net, X, off, bpos, idx, T, bias, strict=None if not honest else ~heard, bar=bar[slot])
        lo, hi, want = bar[slot] - 2.0, bar[slot] + 1.5, None    # how far the dial may move: never pad with steps it finds very unlikely
        for _ in range(2):                                      # two rounds of eight settings side by side (plus the ordinary one)
            biases = np.append(np.linspace(lo, hi, 8), bar[slot]); chosen, score = run(biases); n = chosen[:8].sum(1)
            if want is None:                                    # the stretch the chooser itself considers chart-worthy, at the ordinary setting
                t = idx[chosen[8]] / FPS if chosen[8].sum() >= 8 else idx / FPS
                want = meta["level_nps"][str(level)] * density * max(t[-1] - t[0], 10.0)
            k = int(np.argmin(np.abs(n - want)))
            lo, hi = biases[max(k - 1, 0)], biases[min(k + 1, 7)]
        chosen, score = chosen[k].copy(), score[k]
        if above is not None:
            chosen[0] = True                                    # every level starts on the first step of the level above that fits its grid
        if honest:                                              # no more steps on silence than human charts of the level it really reaches
            c = np.flatnonzero(chosen)
            real = min(level, level_of(len(c) / max((idx[c[-1]] - idx[c[0]]) / FPS, 1.0), meta)) if len(c) else level
            chosen[:] = False; chosen[c[pick(score[c], heard[c], len(c), OFF_EVENT[int(meta["level_slots"][str(real)])])]] = True
        if chosen.sum() < 8:
            continue
        above = tick[chosen]
        out.append((slot, level, above, sm))
    return out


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


def make(path, title=None, artist=None, out="songs", style="ddr_ac", seed=0, slots=range(5), meta=None, models=None, dev=None, density=1.0, levels=None,
         honest=True, follow=None):
    """levels: which level numbers to write a chart for (v3 timing models; default in runs/meta.json is every level 1-19).
    honest: a step below the model's confidence bar is only added where something audibly starts, and each chart is
            labelled with the level its density actually reaches (a sparse song tops out lower; duplicates are dropped).
            Turn off to get exactly the levels asked for (used by the whole-pipeline test).
    follow: "vocals", "drums", "bass" or "other" = separate the song into those four parts first (Demucs; seconds on the
            GPU, a minute or two without) and prefer steps where that part starts a sound. A matter of taste, not accuracy:
            human charts follow the drums (src/stems_study.py). The title gets the part's name appended.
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
    events = audible(mel)
    lead = None                                                   # per frame: does the part being followed start a sound here?
    if follow:
        import hear, stems_study
        lead = stems_study.onset_flags(hear.stems({"audio": str(path)}, str(dev)))[:, stems_study.STEMS.index(follow)]
        lead = np.concatenate([lead, np.zeros(max(len(events) - len(lead), 0), bool)])[: len(events)]
        events, title = events | lead, f"{title} ({follow})"
    # what to write: (named difficulty 0-4, level number or None)
    wanted = [(int(meta["level_slots"][str(lv)]), int(lv)) for lv in (levels or meta["levels"])] if by_level else [(sl, None) for sl in slots]
    # 1. timing: where the steps go, for every chart wanted
    hamming = np.hamming(5) / np.hamming(5).sum()
    picked = []                                                   # (slot, level, tick positions, smoothed probability curve)
    memory = by_level and meta.get("rhythm")
    if memory:                                                    # step-by-step choice with memory; it also takes care of the ladder (1b)
        import rhythm
        net, info_r = rhythm.load(meta["rhythm"])
        probs = {level: predict3(placer, mel, bf, slot, STYLES[style], dev, pack=pack, meter=level) for slot, level in wanted}
        picked = sorted(with_memory(net, {int(k): v for k, v in info_r["bias"].items()}, wanted, probs, grid, beats, downs, mel, events, meta, style, honest, density),
                        key=lambda x: x[1])
        wanted = []
    for slot, level in wanted:
        if by_level:                                            # ask for a level number in the style of one game release
            prob = predict3(placer, mel, bf, slot, STYLES[style], dev, pack=pack, meter=level, nps=meta["level_nps"][str(level)] * density)
        else:                                                   # older models: ask for a typical number of steps per second
            prob = predict(placer, mel, bf, slot, STYLES[style], meta["nps"][style][slot] * density, dev)
        idx, strength = peaks(prob, 0.02)
        tick = snap(idx / FPS, grid, GRID_STEP[slot])           # where each candidate would be written (-1: fits nowhere)
        # separate bars for on-beat, off-beat and finer steps, so the mix of rhythms matches human charts of this difficulty
        score = strength / np.array(meta["class_thresholds"][str(slot)])[rhythm_class(grid.beat_at(idx / FPS))]
        at = np.clip(np.round(grid.time_at(tick / TICKS) * FPS).astype(int), 0, len(events) - 1)   # frame where each would be written
        if lead is not None:                                    # following one part: its sounds count double, everything else half
            score = score * np.where(lead[at], 2.0, 0.5)
        keep = (score >= 1.0) & (tick >= 0)
        if by_level:      # ... moved together, chart by chart, until the chart has the density typical of the level asked for.
            # "Heard" is judged where the step will be written, not where the model pointed: snapping can move a step off its sound.
            heard = events[at] & (tick >= 0)
            # A step the model is not confident about is only eligible if something audibly starts there.
            ok = (keep | heard) if honest else (tick >= 0)
            f, inside = density_factor(idx[ok] / FPS, score[ok], meta["level_nps"][str(level)] * density)
            sel = np.zeros(len(idx), bool); sel[np.flatnonzero(ok)] = (score[ok] >= f) & (inside | keep[ok])
            keep = sel
            if honest:    # even confident steps: no more of them on silence than human charts have (weakest ones go first)
                chosen = np.flatnonzero(keep)                       # (the share allowed is that of the level this chart really reaches)
                real = min(level, level_of(len(chosen) / max((idx[chosen[-1]] - idx[chosen[0]]) / FPS, 1.0), meta)) if len(chosen) else level
                keep[:] = False
                keep[chosen[pick(score[chosen], heard[chosen], len(chosen), OFF_EVENT[int(meta["level_slots"][str(real)])])]] = True
        ticks = np.unique(tick[keep])
        if len(ticks) < 8:
            continue
        picked.append((slot, level, ticks, np.convolve(prob, hamming, "same")))
    # 1b. one song, one ladder: every level's steps are taken from the steps of the level above it (in human chart sets
    #     91-94% of an easier chart's steps reappear in the harder one). Going down from the hardest chart, a level keeps
    #     as many steps as it chose on its own, picked from the harder chart's steps by its own model's confidence there.
    if by_level and not memory and len(picked) > 1:
        picked.sort(key=lambda x: -x[1])
        for i in range(1, len(picked)):
            slot, level, own, sm = picked[i]
            above = picked[i - 1][2]
            unit = int(GRID_STEP[slot] * TICKS)
            fits = (above % unit == 0) | (slot >= 2)             # Beginner / Easy only take quarter / 8th-note positions
            fr = np.clip(np.round(grid.time_at(above / TICKS) * FPS).astype(int), 1, len(sm) - 2)
            conf = np.maximum(np.maximum(sm[fr - 1], sm[fr]), sm[fr + 1]) / np.array(meta["class_thresholds"][str(slot)])[rhythm_class(above / TICKS)]
            cand = np.flatnonzero(fits)
            order = cand[pick(conf[cand], events[fr[cand]] | (not honest), min(len(own), len(cand)), OFF_EVENT[slot])]
            picked[i] = (slot, level, np.sort(above[order]), sm)
        picked.sort(key=lambda x: x[1])
    if by_level and honest and picked:
        # label each chart by the level whose typical density it actually reaches (never above the level asked for);
        # a chart that only repeats a lower level's label is dropped
        kept, last = [], 0
        for slot, level, ticks, sm in picked:
            if len(ticks) < 8:
                continue
            t = grid.time_at(ticks / TICKS)
            real = min(level, level_of(len(ticks) / max(t[-1] - t[0], 1.0), meta))
            if real > last:
                kept.append((slot, real, ticks, sm)); last = real       # the difficulty name stays: it says which note values the chart uses
        picked = kept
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
    written = write_arrows_many(arrow, todo, dev, jump_bias=meta.get("jump_bias", 0.0), jack_bias=meta.get("jack_bias", 0.0))
    for attempt in (1, 2, 3):
        redo = [i for i, st in enumerate(written) if off(todo[i], st)]
        if not redo:
            break
        again = write_arrows_many(arrow, [dict(todo[i], seed=seed + attempt) for i in redo], dev,
                                  jump_bias=meta.get("jump_bias", 0.0) - 0.3 * attempt, hold_bias=-0.6 * attempt, jack_bias=meta.get("jack_bias", 0.0))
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
    if len(sys.argv) == 1:                                        # no arguments: self-check of the selection helper
        conf = np.array([.9, .8, .7, .6, .5, .4]); heard = np.array([1, 0, 0, 1, 1, 1], bool)
        assert sorted(pick(conf, heard, 4, 0.25)) == [0, 1, 3, 4] and sorted(pick(conf, heard, 4, 0.0)) == [0, 3, 4, 5] and len(pick(conf, heard, 9, 1.0)) == 6
        sys.exit("generate.py self-check passed; usage: python src/generate.py path/to/song.mp3")
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--title"); ap.add_argument("--artist")
    ap.add_argument("--out", default="songs"); ap.add_argument("--style", default="ddr_ac", choices=list(STYLES))
    ap.add_argument("--seed", type=int, default=0, help="different seeds give different arrow patterns on the same steps")
    ap.add_argument("--density", type=float, default=1.0, help="older timing models: 1.2 asks for about 20%% more steps")
    ap.add_argument("--levels", help="which levels to write, e.g. 3,6,9,12 (default: every level 1-19)")
    ap.add_argument("--follow", choices=["vocals", "drums", "bass", "other"], help="prefer steps where this part of the song starts a sound")
    a = ap.parse_args()
    lv = [int(x) for x in a.levels.split(",")] if a.levels else None
    print(json.dumps(make(a.audio, a.title, a.artist, a.out, a.style, a.seed, density=a.density, levels=lv, follow=a.follow), indent=1))
