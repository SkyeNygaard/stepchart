"""Song file in, StepMania song folder out: one chart for every level asked for (DDR style by default).

  python src/generate.py path/to/song.mp3 [--title T] [--artist A] [--out songs] [--style ddr_ac] [--seed 0]

Needs only runs/ (the rhythm writer, arrow and freeze-length models and runs/meta.json), not the training data.
The work itself is chart_steps, which never runs a network (src/nets.py): make() answers its requests with PyTorch here,
the web page answers the same requests with ONNX Runtime in the browser. Torch is only imported to load the models.
(The timing network, the step-by-step rhythm chooser, the bar-at-a-time rhythm network and the relabelling of levels
by density went on 11-19: the rhythm writer replaced them. NOTEBOOK 11-19, "Old pipeline deleted".)
"""
import argparse, json, math, pathlib, re, shutil, subprocess, sys, zlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np
from prep import decode, logmel
from beats import track_steps
import cuts
from nets import drive, torch_runner
from place import STYLES, FPS
from place3 import PACK_INDEX
from arrows import arrow_steps, step_audio, load_model as load_arrows
from chart import tempo_map, chart_rows, sm_text, onset_strength, sync_check, TICKS, SLOT_NAMES, GRID_SHIFT

READY = 2.0                                    # seconds before a chart's first arrow, so the player sees it coming
QUIET = -1.0                                   # the lowest the intensity curve goes (intensity: a measure the tests use)


FAST = 0.17                                    # seconds: steps closer together than this (6 a second) count as a fast run


def stamina(t):
    """(longest run of steps less than FAST apart, most steps in any 8 seconds) of a chart with step times t."""
    t = np.unique(np.round(np.asarray(t, float), 3)); best = cur = 0
    for f in np.diff(t) < FAST:
        cur = cur + 1 if f else 0; best = max(best, cur)
    return (best + 1 if best else 0), int((np.searchsorted(t, t + 8.0, "left") - np.arange(len(t))).max()) if len(t) else 0


def audible(mel):
    """True for every 10 ms frame where something audibly starts within 20 ms: the onset curve of the mixed sound is half
    a standard deviation above its average. Human charts put 91-99% of their steps on such moments up to level 12."""
    f = onset_strength(mel)
    z = (f - f.mean()) / (f.std() + 1e-6) - 0.5
    return np.maximum.reduce([np.roll(z, d) for d in (-2, -1, 0, 1, 2)]) > 0


def intensity(mel):
    """How intense the song is at each 10 ms frame, in standard deviations from its own average (QUIET..2), two seconds
    at a time: how loud the whole mix is. The timing model follows the drums, and a drum loop is the same in a
    bare intro and a full chorus: on a 4-minute song the top level stayed between 3 and 5 steps a second throughout.
    Human charts put more steps where the mix is louder (a link of +0.3 across 770 charts, over and above what the timing
    model expects) and differ 20-40% more from section to section than the model's expectation does."""
    T = len(mel); x = np.convolve(np.pad(np.asarray(mel, np.float32).mean(1), FPS, "edge"), np.ones(2 * FPS) / (2 * FPS), "valid")[:T]
    return np.maximum(np.clip((x - x.mean()) / (x.std() + 1e-6), -2, 2), QUIET).astype(np.float32)


_ARROWS_CPU = {}                                                  # the arrow network on the CPU, for arrows.cached (fast_runner)


def fast_runner(meta, dev, arrow):
    """nets.torch_runner, with the rhythm writer (src/writer.py) and the arrow model answered on the CPU with their
    earlier work kept (writer.torch_answers, arrows.cached)."""
    import arrows, writer
    run = torch_runner(dev, arrow, beats=meta.get("beats", "final0"))
    if meta["arrows"] not in _ARROWS_CPU:
        _ARROWS_CPU[meta["arrows"]] = load_arrows(meta["arrows"], "cpu")
    fast = {"arrows": arrows.cached(_ARROWS_CPU[meta["arrows"]])}
    fast.update(writer.torch_answers(writer.load(meta["fill"])))
    if meta.get("joint"):                                         # ... and, for a combined model, its arrow part
        fast["arrows"], fast["jdur"] = arrows.cached_joint(writer.load(meta["fill"]).arr)
    return lambda name, x: fast[name](x) if name in fast else run(name, x)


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


def clean(x):
    """Without the characters that have a meaning inside a .sm file."""
    return re.sub(r"/(?=/)", "/ ", re.sub(r"[;:#\\]", " ", x)).strip()      # and "//", which starts a comment


def chart_steps(mel, wav22, title, artist, music, meta, style="ddr_ac", seed=0, levels=None):
    """Generator (nets.drive): the whole generator after decoding, numpy only. mel = logmel of the song (32 kHz),
    wav22 = the same song mono at 22.05 kHz (for the beat tracker), music = the audio file name the .sm points to,
    meta = runs/meta.json.
    Returns (.sm text, info: tempo, title, artist, per-chart summary, seconds, models). The browser runs the two stages
    separately: every level's steps first, then arrows only for the level the player picks, the others when the song is
    downloaded."""
    song = yield from timing_steps(mel, wav22, title, artist, music, meta, style, seed, levels)
    written = yield from arrow_charts(song, range(len(song["todo"])))
    return sm_of(song, written)


STYLE_SHARED = (0.45, 0.65)     # how alike two difficulties of one human song are in their share of jumps, of freezes (correlation, 976 songs)


def style_shares(meta, slot, level, seed, title):
    """The share of jumps and of freezes a chart is asked for. meta["arrow_style"]: the difficulty's human average, the
    same for every chart - which gave charts half the variety of human ones (jump share 0.073 +- 0.032 across test charts,
    human 0.076 +- 0.058). With meta["arrow_style_q"] (per difficulty, the human 5th to 95th percentiles of each share,
    rescaled to the human average): drawn from that spread, partly per song (from its title) and partly per chart, so a
    song has a character its levels share as far as a human song's do."""
    spread = (meta.get("arrow_style_q") or {}).get(str(slot))
    if not spread:
        return meta.get("arrow_style", {}).get(str(slot), (0, 0))
    z = lambda *key: np.random.default_rng([seed, zlib.crc32(title.encode()), *key]).normal(size=2)
    u = [0.5 * (1 + math.erf((math.sqrt(r) * a + math.sqrt(1 - r) * c) / math.sqrt(2))) for r, a, c in zip(STYLE_SHARED, z(), z(level))]
    return tuple(float(np.interp(v, np.linspace(0.05, 0.95, 19), q)) for v, q in zip(u, spread))


def timing_steps(mel, wav22, title, artist, music, meta, style="ddr_ac", seed=0, levels=None, known=None):
    """Generator (nets.drive): everything before the arrows - beats, tempo grid, and the steps of every level asked for
    (the rhythm writer, src/writer.py). Returns the song for arrow_charts / sm_of: song["todo"] holds one chart per level
    with at least 8 steps, each with its "level" and named difficulty "slot". known: [[seconds, 1 at a bar start], ...], beats
    already known (a cut of a song written before, its grid carried across the joins): used instead of the tracked ones."""
    import writer
    title, artist = clean(title), clean(artist)
    logits, beats, downs = yield from track_steps(wav22)
    if known:                                                     # (less the shift tempo_map adds again: the grid comes out as it was)
        k = np.asarray(known, float); beats = k[:, 0] - GRID_SHIFT; downs = beats[k[:, 1] > 0]
    grid, info = tempo_map(beats, downs, onset=onset_strength(mel), **({"double_below": meta["double_below"]} if "double_below" in meta else {}))
    pack = PACK_INDEX.get(meta.get("pack"), 0)                    # the game release whose style is asked for
    events = audible(mel)                                         # (for the reported share of steps on a sound)
    wanted = [(int(meta["level_slots"][str(lv)]), int(lv)) for lv in (levels or meta["levels"])]     # (named difficulty 0-4, level number)
    picked, info["style_code"] = yield from writer.rhythms(meta, wanted, grid, mel, seed, title, pack, style, beat=logits)
    picked.sort(key=lambda x: x[1])
    if not meta.get("ddr_intro"):                                 # no arrow before the player has had time to see the first one
        picked = [(sl, lv, tk[grid.time_at(tk / TICKS) >= READY], sm) for sl, lv, tk, sm in picked]
        picked = [x for x in picked if len(x[2]) >= 8]
    todo = []
    for slot, level, ticks, w in picked:
        b = ticks / TICKS
        t = grid.time_at(b)
        near = None
        if meta.get("joint") and isinstance(w, dict):             # the combined model (NOTEBOOK 11-19): each step's half bar and the 4 after it, as the writer heard them
            E = np.concatenate([w["E"], np.zeros((5, w["E"].shape[1]), np.float32)]); j = np.floor(b / 2 + 1e-6).astype(int) - w["u0"]
            near = np.stack([E[np.clip(j + k, 0, len(E) - 1)] for k in range(5)], 1).astype(np.float32)
        js, hs = style_shares(meta, slot, level, seed, title)
        fr = np.clip(np.round(t * FPS).astype(int), 0, len(events) - 1)
        todo.append(dict(t=t, beat=b, slot=slot, style=STYLES[style], nps=len(t) / max(float(t[-1] - t[0]), 1.0), level=level,     # (steps a second, first step to last: as the arrow network was trained, index.py)
                         on_sound=float(events[fr].mean()),
                         audio=step_audio(mel, np.round(t * FPS).astype(int)), pack=pack, meter=level, seed=[seed, zlib.crc32(title.encode()), level],   # (its own random draws: until 2026-11-16
                         # every chart of every song drew its arrows from one and the same sequence - 87% of charts began on Right, a third with Right Down Left)
                         sty=(10 * js, 10 * hs, 1) if js or hs else None, near=near))
    # name the charts. A .sm file has five named difficulties; with one chart per level, the level in the middle of each
    # difficulty's range takes the name and the others are stored as "Edit" charts.
    named = {}
    for c in todo:
        named.setdefault(c["slot"], []).append(c["level"])
    named = {sl: sorted(lv)[len(lv) // 2] for sl, lv in named.items()}
    sample = float(grid.time_at(np.floor(grid.beat_at(mel.shape[0] / FPS * 0.35) / 4) * 4))
    return dict(todo=todo, named=named, grid=grid, info=info, sample=sample, title=title, artist=artist, music=music, meta=meta,
                seed=seed, mel=mel)


def arrow_charts(song, which):
    """Generator (nets.drive): arrows for the charts song["todo"][i], i in which -> {i: steps}. Each chart's arrows depend
    only on its own steps and seed, so writing one chart now and the rest later gives the same charts as writing them all
    at once. (Charts that ran away into many jumps or freezes were written again until 11-19; switched off, such charts
    were still rarer than in human charts - 7% against 9% - and the judge and critic did not move.)"""
    todo, meta, idx = song["todo"], song["meta"], list(which)
    echo = dict(mirror=meta.get("echo_mirror", 0.0))   # bars that mirror a recent bar (arrows.echo_plan)
    if meta.get("joint"):                                         # the combined model writes arrows and freeze lengths itself
        echo["joint"] = True
    elif meta.get("hold_model"):                                  # freeze lengths from their own small network (src/holdlen.py)
        echo["hold_model"] = dict(np.load(f"runs/{meta['hold_model']}.npz"))
    if meta.get("arrows_look"):                                   # a shorter look-back (11-17 test): a step looks back look/2 to look steps instead of 96 to 192
        echo["look"] = int(meta["arrows_look"])
    echo["temperature"] = meta.get("arrow_temp", 1.0)             # below 1: the arrow model keeps to its likeliest choices; above: bolder
    out = yield from arrow_steps([todo[i] for i in idx], **echo)
    last = float(np.floor(song["grid"].beat_at(len(song["mel"]) / FPS))) - 1.0      # a whole beat before the music's last beat
    return {i: end_holds(st, last) for i, st in zip(idx, out)}


def end_holds(steps, last):
    """Every freeze ends by beat `last` (one beat before the song's audio ends); one that would be under a quarter beat
    long becomes a plain step. steps: [(beat, panels 0 none / 1 step / 2 freeze, freeze lengths in beats)]."""
    out = []
    for b, st, hl in steps:
        st, hl = list(st), list(hl)
        for p in range(len(st)):
            if st[p] == 2 and b + hl[p] > last:
                st[p], hl[p] = (2, last - b) if last - b >= 0.25 else (1, 0.0)
        out.append((b, st, hl))
    return out


def sm_of(song, written):
    """(.sm text, info) for the charts in written ({index into song["todo"]: steps}), named as in the full set."""
    todo, named, grid, mel, meta = song["todo"], song["named"], song["grid"], song["mel"], song["meta"]
    charts, summary, k = [], [], 1.0
    if meta.get("true_bpm") and song["info"].get("doubled"):     # 11-18: charted at twice its tempo, written at its own (16ths -> 32nds)
        from chart import Grid
        grid, k = Grid(grid.b / 2, grid.t), 0.5
    for i in sorted(written):
        c, steps = todo[i], [(b * k, st, [h * k for h in hl]) for b, st, hl in written[i]]
        meter = c["level"]
        is_named = named[c["slot"]] == meter
        charts.append((SLOT_NAMES[c["slot"]] if is_named else "Edit", meter, chart_rows(steps), "" if is_named else f"Level {meter}"))
        shift, sharp, _ = sync_check(mel, c["t"])               # independent check: do the written steps sit on the audio's onsets?
        summary.append({"difficulty": SLOT_NAMES[c["slot"]], "level": meter, "steps": len(steps), "steps_per_second": round(float(c["nps"]), 2),
                        "on_sound": round(c["on_sound"], 2),           # share of its steps where something audibly starts
                        "sync_shift_ms": 10 * shift, "sync_sharpness": round(sharp, 1),
                        "jumps": sum(1 for _, st, _ in steps if sum(v > 0 for v in st) > 1), "holds": sum(1 for _, st, _ in steps if 2 in st)})
    info = dict(song["info"], title=song["title"], artist=song["artist"], charts=summary, seconds=round(mel.shape[0] / FPS, 1),
                models=[meta["fill"], meta["arrows"]])
    return sm_text(song["title"], song["artist"], song["music"], grid, charts, preview_start=max(song["sample"], 0)), info


def make(path, title=None, artist=None, out="songs", style="ddr_ac", seed=0, meta=None, arrow=None, dev=None, levels=None,
         crop=0.0, style_code=None):
    """arrow: the arrow model (arrows.load_model), if already loaded.
    crop: 0 (default) = chart the song exactly as given. A number: a song more than half a minute longer than this many
            seconds is first cut down to about this length the way DDR cuts are made - the opening, then the ending,
            joined on a bar line (src/cuts.py). Off by default because the joins do not sound good enough; a better way
            to shorten a song to about two minutes is still to do.
    style_code: 1-8 = write every level in that charting style (src/writer.py style_for; README, Results 12); None = each
            level draws one, the same every time for the same title and seed.
    levels: which level numbers to write a chart for (default in runs/meta.json: every level 1-19).
    (--follow, which separated the song into instruments and changed only the reported share of steps on a sound, never
    the chart, went on 11-19.)"""
    import torch
    path = pathlib.Path(path)
    meta = meta or json.load(open("runs/meta.json"))
    if style_code:
        meta = dict(meta, style_code=int(style_code))
    dev = dev or torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    arrow = arrow or load_arrows(meta["arrows"], dev)
    tag_title, tag_artist = tags(path)
    title, artist = clean(title or tag_title), clean(artist or tag_artist)
    pieces = None                                                 # which stretches of the original the cut is made of
    if crop and cuts.seconds(path) > crop + 30:
        import soundfile, tempfile
        sound, pieces = cuts.crop(path, crop, str(dev))
        path = pathlib.Path(tempfile.mkdtemp()) / "cut.wav"       # from here on the cut is the song
        soundfile.write(str(path), sound, 44100)
    mel = logmel(decode(path))
    safe = re.sub(r"[^\w .,'()&!+-]", "_", title).strip() or "song"
    music = safe + ".ogg"
    text, info = drive(chart_steps(mel, decode(path, 22050), title, artist, music, meta, style, seed, levels), fast_runner(meta, dev, arrow))
    folder = pathlib.Path(out) / safe
    folder.mkdir(parents=True, exist_ok=True)
    # Always write Ogg Vorbis made from the same ffmpeg decode we analysed. MP3 players disagree by tens of milliseconds
    # about where an MP3 starts; with Ogg, what StepMania plays is exactly the timeline the chart was written against.
    if path.suffix.lower() == ".ogg":
        shutil.copyfile(path, folder / music)
    else:
        import soundfile as sf
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "2", "-ar", "44100", "-f", "f32le", "-"], capture_output=True, check=True).stdout
        pcm = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)
        with sf.SoundFile(str(folder / music), "w", 44100, 2, format="OGG", subtype="VORBIS") as f:
            for a in range(0, len(pcm), 44100):                 # one second at a time (libsndfile dislikes huge Ogg writes)
                f.write(pcm[a:a + 44100])
    (folder / (safe + ".sm")).write_text(text)
    info.update({"folder": str(folder), "play": str(folder / "play.html"),
                 "kept_from_original": [[round(a, 2), round(b, 2)] for a, b in pieces] if pieces else "whole song"})
    (folder / "info.json").write_text(json.dumps(info, indent=1))
    import preview
    preview.write(folder)                                         # after info.json: the play page shows each level's share of steps on a sound
    return info


if __name__ == "__main__":
    if len(sys.argv) == 1:                                        # end_holds: a freeze past the limit is cut back to it, one too short
        assert end_holds([(10.0, [2, 0, 1, 2], [4.0, 0, 0, 1.0]), (13.9, [0, 2, 0, 0], [0, 2.0])], 13.0) == [(10.0, [2, 0, 1, 2], [3.0, 0, 0, 1.0]), (13.9, [0, 1, 0, 0], [0, 0.0])]
    if len(sys.argv) == 1:                                        # no arguments: self-check of the measures
        T = 60 * FPS
        stream = np.r_[np.arange(0, 20, 1.0), 20 + 0.1 * np.arange(6)]     # one step a second, then six fast ones
        assert stamina(stream) == (6, 13)
        mel = np.zeros((T, 80), np.float32); mel[30 * FPS:] = 3.0; arc = intensity(mel)                             # a song that gets louder half-way
        assert arc[:25 * FPS].max() <= QUIET + 0.1 and arc[:25 * FPS].min() >= QUIET and arc[35 * FPS:].min() > 0.9
        print("generate.py self-check passed; usage: python src/generate.py path/to/song.mp3"); sys.exit(0)
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--title"); ap.add_argument("--artist")
    ap.add_argument("--out", default="songs"); ap.add_argument("--style", default="ddr_ac", choices=list(STYLES))
    ap.add_argument("--seed", type=int, default=0, help="different seeds give different arrow patterns on the same steps")
    ap.add_argument("--levels", help="which levels to write, e.g. 3,6,9,12 (default: every level 1-19)")
    ap.add_argument("--crop", type=float, default=0.0, help="cut long songs down to about this many seconds, DDR style (default 0 = chart the song as it is)")
    ap.add_argument("--style-code", type=int, choices=range(1, 9), help="charting style 1-8 (default: drawn per level): 1 changeable, 2 steady and sparse, "
                    "3 lots of rests, 4 steady and busy, 5 sixteenth-heavy, 6 many rhythms and off-beats, 7 middle of the road, 8 rare outliers")
    a = ap.parse_args()
    lv = [int(x) for x in a.levels.split(",")] if a.levels else None
    print(json.dumps(make(a.audio, a.title, a.artist, a.out, a.style, a.seed, levels=lv, crop=a.crop, style_code=a.style_code), indent=1))
