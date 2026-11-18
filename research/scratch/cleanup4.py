"""Cleanup 4 (NOTEBOOK 11-17, "the six-rule rerun"): four hand-written rules out of the generator, after three seeds
showed the pipeline no worse without them - vocal-led stretches with their sung-note freezes (rule 25), instrument
pushes on arrows (53), style strength (28), rhythms allowed per difficulty (29). Nothing separates a song into
instruments any more except --follow. bars.py keeps its "guide" and "own" handling until the tests that use them
(free_run.py, fill.py) are done. Proof asked: ident_cpu.py - the new code against the old with the four switched off.
  python research/scratch/cleanup4.py        (run once, in the checkout to be changed)"""
import pathlib, re

def edit(path, subs, cut=()):
    p = pathlib.Path(path); s = p.read_text()
    for a, b in cut:                                            # whole blocks: from the line starting with a up to the line starting with b
        i = s.index("\n" + a) + 1; j = s.index("\n" + b, i) + 1; s = s[:i] + s[j:]
    for old, new in subs:
        assert s.count(old) == 1, (path, old[:70], s.count(old)); s = s.replace(old, new)
    p.write_text(s)

edit("src/generate.py", cut=[("VOICE = 1.8", "def audible("), ("def vocal_led(", "def with_memory(")] if False else [("def vocal_led(", "def with_memory(")], subs=[
    ('''def intensity(mel, st=None, carried=None):
    """How intense the song is at each 10 ms frame, in standard deviations from its own average (QUIET..2), two seconds
    at a time: how loud the whole mix is and - if the song has been separated (st = hear.stems) - how loud the vocal, the bass
    and the other instruments each are, averaged. The timing model follows the drums, and a drum loop is the same in a
''', '''def intensity(mel):
    """How intense the song is at each 10 ms frame, in standard deviations from its own average (QUIET..2), two seconds
    at a time: how loud the whole mix is. The timing model follows the drums, and a drum loop is the same in a
'''),
    ('''    model expects) and differ 20-40% more from section to section than the model's expectation does.
    carried: [T] stretches the vocal carries alone (vocal_led). There the mix is thin by definition, so the vocal decides:
    how loud it is and how fast its syllables come, against its own average - a rapper going hard over a dropped beat is
    a peak, a soft line over nothing is not."""
    T = len(mel); sm = lambda x: np.convolve(np.pad(x, FPS, "edge"), np.ones(2 * FPS) / (2 * FPS), "valid")[:T]
    parts = [np.asarray(mel, np.float32).mean(1)]
    if st is not None:
        st = np.concatenate([st, np.repeat(st[-1:], max(T - len(st), 0), 0)])[:T]
        parts += [st[:, 22 * k + 20].astype(np.float32) for k in (1, 2, 3)]
    z = lambda x: np.clip((x - x.mean()) / (x.std() + 1e-6), -2, 2)
    arc = np.mean([z(sm(x)) for x in parts], 0)
    if st is not None and carried is not None and carried.any():
        rise = st[:, 87].astype(np.float32); rise = (rise - rise.mean()) / (rise.std() + 1e-6)
        syll = np.r_[False, (rise[1:-1] > 1) & (rise[1:-1] >= rise[:-2]) & (rise[1:-1] > rise[2:]), False].astype(np.float32)
        arc = np.where(carried, (z(sm(parts[3])) + z(sm(syll))) / 2, arc)
    return np.maximum(arc, QUIET).astype(np.float32)
''', '''    model expects) and differ 20-40% more from section to section than the model's expectation does."""
    T = len(mel); x = np.convolve(np.pad(np.asarray(mel, np.float32).mean(1), FPS, "edge"), np.ones(2 * FPS) / (2 * FPS), "valid")[:T]
    return np.maximum(np.clip((x - x.mean()) / (x.std() + 1e-6), -2, 2), QUIET).astype(np.float32)
'''),
    ("mel, events, lead, meta, style, honest, density, strong=None, arc=None):", "mel, events, lead, meta, style, honest, density, arc=None):"),
    ('''such steps count double and all others half. strong: level -> per frame, a line the
    vocal carries (vocal_led): the chooser judges a step by the drums it hears and would leave these out, so they go in.
''', '''such steps count double and all others half.
'''),
    ('''        if strong is not None:
            shift = (0 if shift is None else shift) + 6.0 * np.maximum.reduce([strong[level][np.clip(at + d, 0, T - 1)] for d in (-1, 0, 1)])
''', ""),
    ("density=1.0, lead=None, alive=None, lift=None, sure=None, later=None):", "density=1.0, lead=None, alive=None, sure=None, later=None):"),
    ('''    if lift is not None:                                            # where the vocal carries the song, its sound starts count too (vocal_led)
        z = np.maximum(z, lift)
''', ""),
    ('''    own = stock["by_slot"].cumsum(1) >= meta["bars_own"] if meta.get("bars_own") and "by_slot" in stock else None   # [V, 5]: rhythms human charts of this difficulty or an easier one use
''', ""),
    ('''seed=[seed, zlib.crc32(title.encode()), level], own=None if own is None else own[:, slot], guide=meta.get("bars_guide", 1.0),
''', '''seed=[seed, zlib.crc32(title.encode()), level],
'''),
    ('''def chart_steps(mel, wav22, title, artist, music, meta, style="ddr_ac", seed=0, density=1.0, levels=None, honest=True, lead=None, inst=None, relabel=None):''',
     '''def chart_steps(mel, wav22, title, artist, music, meta, style="ddr_ac", seed=0, density=1.0, levels=None, honest=True, lead=None, relabel=None):'''),
    ("style, seed, density, levels, honest, lead, inst, relabel)", "style, seed, density, levels, honest, lead, relabel)"),
    ('''def timing_steps(mel, wav22, title, artist, music, meta, style="ddr_ac", seed=0, density=1.0, levels=None, honest=True, lead=None, inst=None, relabel=None):''',
     '''def timing_steps(mel, wav22, title, artist, music, meta, style="ddr_ac", seed=0, density=1.0, levels=None, honest=True, lead=None, relabel=None):'''),
    ('''    per kept level, each with its "level" and named difficulty "slot".
    inst: the song separated into drums / bass / other / vocals (hear.stems: [frames, 88]); make does that when the
    settings ask for instrument-aware jumps and freezes or for following the vocal where it carries the song."""
''', '''    per kept level, each with its "level" and named difficulty "slot"."""
'''),
    ("    # With the bar model and no separated instruments, only the hardest level's timing is needed before the rhythm starts\n",
     "    # With the bar model, only the hardest level's timing is needed before the rhythm starts\n"),
    ('''    late = bool(meta.get("bars")) and inst is None\n''', '''    late = bool(meta.get("bars"))\n'''),
    ('''    led = flags = None
    if inst is not None:
        import stems_study
        flags = stems_study.onset_flags(inst)                     # [frames, 4]: does that part start a sound here?
        led = vocal_led(inst, probs, grid, {lv: GRID_STEP[sl] for sl, lv in wanted}) if meta.get("vocal_led", True) else None
    if led is not None:                                           # stretches the vocal carries: its sound starts stand in for drum hits
        probs = led["probs"]
        events = events | np.maximum.reduce([np.roll(led["heard"], d) for d in (-2, -1, 0, 1, 2)])
        info["vocal_led_lines"] = int(led["heard"].sum())           # grid lines that took a syllable
''', ""),
    ('''    arc = strength * intensity(mel, inst, None if led is None else led["carried"]) if strength else None\n''', '''    arc = strength * intensity(mel) if strength else None\n'''),
    ('''style, honest, seed, title, pack, density, lead, alive, None if led is None else led["lift"], sure,\n''', '''style, honest, seed, title, pack, density, lead, alive, sure,\n'''),
    ('''        rings = None if led is None else np.maximum.reduce([led["ring"][np.clip(fr + d, 0, len(events) - 1)] for d in (-1, 0, 1)])\n''', ""),
    ('''                         freeze=None if rings is None else np.where(rings > 0, grid.beat_at(t + rings) - b, 0.0),   # a sung note that rings on: a freeze that long\n''', ""),
    ('''shape=tuple(meta.get("echo_shape", (0.0, 0.0))),
                inst=tuple(meta.get("inst_bias", (0.0,) * 5)))   # bars''', '''shape=tuple(meta.get("echo_shape", (0.0, 0.0))))   # bars'''),
    ('''    stems: the song separated into drums / bass / other / vocals (hear.stems), if already known (the tests read it from
            disk); otherwise it is separated here. Used for instrument-aware jumps and freezes, for "follow", and for
            following the vocal through stretches where the drums drop out (vocal_led; settings "vocal_led": false = off).
''', '''    stems: the song separated into drums / bass / other / vocals (hear.stems), if already known; otherwise "follow"
            separates it here. Nothing else uses it.
'''),
    ('''    need = follow or any(meta.get("inst_bias", ())) or meta.get("vocal_led", True)
    if stems is None and need:''', '''    if stems is None and follow:'''),
    ('''levels, honest, lead,
                                   stems if need else None, relabel),''', '''levels, honest, lead, relabel),'''),
    (''' and intensity(mel, st).shape == (T,)\n''', "\n"),
    ('''    ap.add_argument("--style-strength", type=float, help="how strongly the charting style counts (default 1.5; 1 = as the model learned it, 2-3 = styles further apart)")\n''', ""),
    ('''    meta = dict(json.load(open("runs/meta.json")), bars_guide=a.style_strength) if a.style_strength else None
    print(json.dumps(make(a.audio, a.title, a.artist, a.out, a.style, a.seed, meta=meta, density''', '''    print(json.dumps(make(a.audio, a.title, a.artist, a.out, a.style, a.seed, density'''),
])
p = pathlib.Path("src/generate.py"); s = p.read_text()
s = re.sub(r"\nVOICE = 1\.8[^\n]*\n(?:[ \t]+#[^\n]*\n)*", "\n", s, count=1); assert "VOICE" not in s             # the constant and its comment lines
a = s.index("                         inst=None if flags is None"); b = s.index("                         audio=step_audio(", a); s = s[:a] + s[b:]      # the instrument flags of each step
a = s.index("None if led is None else led[\"strong\"]"); b = s.index("key=lambda x: x[1])", a); s = s[:a].rstrip() + " arc),\n                        " + s[b:]                # with_memory's call
a = s.index("        T = 60 * FPS; st = np.zeros((T, 88)"); b = s.index("        m = {\"stamina\":", a); s = s[:a] + "        T = 60 * FPS\n" + s[b:]                          # the self-check of vocal_led
for gone in ("vocal_led", 'led["', "flags", "rings", "bars_own", "bars_guide", "lift", "inst", "stems if need"):      # (bar_rhythms keeps a "led" of its own, for --follow)
    hits = [l for l in s.split("\n") if re.search(r"\b" + re.escape(gone) + (r"\b" if gone == "inst" else ""), l)]
    assert not hits, (gone, hits[:3])
p.write_text(s)

edit("src/arrows.py", [
    ("shape=(0.0, 0.0), inst=(0.0, 0.0, 0.0, 0.0, 0.0), hold_model=None):", "shape=(0.0, 0.0), hold_model=None):"),
    ('''    inst: for charts that carry "inst" ([steps, 2]: no drum hit at this step; a sung note starts here and no drum hit) -
    (added to the score of starting a freeze where no drum hits, added to the score of a jump there, added again to a
    freeze on a sung note, added to a freeze on a drum hit, added to a jump on a drum hit). Human charts hold freezes on
    sung and sustained notes and jump on drum hits; the last two keep the totals where they were (a foot that is holding
    a freeze cannot jump). Charts that carry "freeze" ([steps]: beats a sung note starting at this step rings on, 0 = none;
    generate.vocal_led) get a freeze of that length there, if a foot is free.
''', ""),
    ('''            if charts[j].get("inst") is not None:
                soft, sung = charts[j]["inst"][i]
                lg += ((inst[0] + inst[2] * sung) * HOLD + inst[1] * JUMP) if soft else (inst[3] * HOLD + inst[4] * JUMP)
            if charts[j].get("freeze") is not None and charts[j]["freeze"][i] > 0 and (ok & (HOLD > 0)).any():
                lg[HOLD == 0] = -np.inf                          # the chart asks for a freeze here (a sung note that rings on) and a foot is free
''', ""),
    ('''                asked = charts[j]["freeze"][i] if charts[j].get("freeze") is not None else 0     # as long as the note rings, if the chart says\n''', ""),
    ("hold_len[j][i, p] = min(asked or dur_beats(int(rngs[j].choice(NDUR, p=pr))), room)", "hold_len[j][i, p] = min(dur_beats(int(rngs[j].choice(NDUR, p=pr))), room)"),
])
edit("src/endtoend.py", [
    ('''        st = pathlib.Path(f"data/hear/stems/{s['id']}.npy")           # the song's separated instruments, if the listening study made them
        stems = np.load(st) if st.exists() and (any(meta.get("inst_bias", ())) or meta.get("vocal_led", True)) else None
''', ""),
    ('''seed=int(meta.get("seed", 0)),   # song in the style of its own release, as its human chart is (seed=N: other random draws)
                    stems=stems)                                       # stems None and the settings want them: make separates the song itself
''', '''seed=int(meta.get("seed", 0)))   # song in the style of its own release, as its human chart is (seed=N: other random draws)
'''),
])
p = pathlib.Path("src/calibrate.py"); s = p.read_text(); n0 = s.count("\n")
s = "".join(l for l in s.splitlines(True) if not re.match(r'\s*"(bars_own|bars_guide|inst_bias)":', l)); assert n0 - s.count("\n") == 3; p.write_text(s)
print("cleanup 4 applied")
