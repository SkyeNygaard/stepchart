"""generate.py: each level's chart is finished (ready-time, honest label, what the arrow writer needs) as soon as its
steps are settled, in the order the levels are written, instead of all at the end - and with the setting "stream" the
generator says so ("level" note), so a browser can show and write that level while the rest is still analysed.
Same charts as before: the steps per chart and their order are unchanged (identity run after this)."""
import pathlib, sys
p = pathlib.Path("src/generate.py"); s = p.read_text()
i = s.index('    if meta.get("bars"):                                          # rhythm one bar at a time, in one of the styles human charts come in')
j = s.index("def arrow_charts(song, which):")
new_tail = '''    # Each chart is finished as soon as its steps are settled, easiest level first (finish): then it is in song["todo"] and its
    # arrows can be written, while the harder levels are still to come.
    song = dict(todo=[], named={}, grid=grid, info=info, sample=float(grid.time_at(np.floor(grid.beat_at(mel.shape[0] / FPS * 0.35) / 4) * 4)),
                title=title, artist=artist, music=music, meta=meta, seed=seed, mel=mel)
    todo, last = song["todo"], [0]

    def finish(slot, level, ticks):
        """One level's steps -> its chart in todo (True), or nothing (False: too few steps, or it only repeats a lower level)."""
        if not meta.get("ddr_intro"):                             # not before the player has had time to see the first arrow
            ticks = ticks[grid.time_at(ticks / TICKS) >= READY]
            if len(ticks) < 8:
                return False
        b = ticks / TICKS
        t = grid.time_at(b)
        if honest:
            # labelled by the level whose typical density it actually reaches - or, if its fast runs and busiest stretches
            # belong to a harder level, by that - (never above the level asked for); a chart that only repeats a lower
            # level's label is dropped. The difficulty name stays: it says which note values the chart uses.
            level = min(level, max(level_of(per_second(t), meta), stamina_level(t, meta)))     # the harder of its density and its stamina
            if level <= last[0]:
                return False
            last[0] = level
        js, hs = style_shares(meta, slot, level, seed, title)
        fr = np.clip(np.round(t * FPS).astype(int), 0, len(events) - 1)
        rings = None if led is None else np.maximum.reduce([led["ring"][np.clip(fr + d, 0, len(events) - 1)] for d in (-1, 0, 1)])
        todo.append(dict(t=t, beat=b, slot=slot, style=STYLES[style], nps=per_second(t), level=level,
                         freeze=None if rings is None else np.where(rings > 0, grid.beat_at(t + rings) - b, 0.0),   # a sung note that rings on: a freeze that long
                         on_sound=float(events[fr].mean()),
                         inst=None if flags is None or not any(meta.get("inst_bias", ())) else (lambda f, c: np.stack([~f[:, 0] & ~c, f[:, 3] & ~f[:, 0] & ~c], 1))(   # where the vocal carries, its
                             flags[np.clip(fr, 0, len(flags) - 1)], np.zeros(len(fr), bool) if led is None else led["carried"][fr]),             # syllables are the drum hits
                         audio=step_audio(mel, np.round(t * FPS).astype(int)), pack=pack, meter=level, seed=[seed, zlib.crc32(title.encode()), level],   # (its own random draws: until 2026-11-16
                         # every chart of every song drew its arrows from one and the same sequence - 87% of charts began on Right, a third with Right Down Left)
                         sty=(10 * js, 10 * hs, 1) if js or hs else None))
        # name the charts. A .sm file has five named difficulties; with one chart per level, the level in the middle of each
        # difficulty's range takes the name and the others are stored as "Edit" charts (so a name can move while levels arrive).
        lv = sorted(c["level"] for c in todo if c["slot"] == slot); song["named"][slot] = lv[len(lv) // 2]
        return True

    if meta.get("bars"):                                          # rhythm one bar at a time, in one of the styles human charts come in
        moved = probs if arc is None else {lv: (lambda q: 1 / (1 + np.exp(-(np.log(q / (1 - q)) + arc))))(np.clip(p.astype(np.float64), 1e-6, 1 - 1e-6)).astype(np.float32)
                                           for lv, p in probs.items()}        # denser where the song is intense, sparser where it is mellow
        gen = bar_rhythms(meta, wanted, moved, grid, mel, events, style, honest, seed, title, pack, density, lead, alive, None if led is None else led["lift"], sure)
        try:                                                      # its network requests pass through; its "level" notes are answered here
            req = next(gen)
            while True:
                if req[0] == "level":
                    if finish(*req[1]) and meta.get("stream"):    # (a browser shows that level at once: src/webgen.py)
                        yield "level", dict(song=song, index=len(todo) - 1)
                    req = gen.send(None)
                else:
                    req = gen.send((yield req))
        except StopIteration as e:
            info["style_code"] = e.value
    else:
        for slot, level, ticks, _ in sorted(with_memory(net, {int(k): v for k, v in chooser["bias"].items()}, wanted, probs, grid, beats, downs, mel, events, lead, meta, style, honest, density,
                                                        None if led is None else led["strong"],     # (no extra push where the vocal carries: the chooser follows a
                                                        arc if arc is None or led is None else np.where(led["carried"], np.minimum(arc, 0), arc)),   # vocal by itself at the upper levels, and with
                                                                                                    # its lines forced in as well, a level-14 chart reached 9 steps a second there)
                                            key=lambda x: x[1]):
            finish(slot, level, ticks)
    return song


'''
s = s[:i] + new_tail + s[j:]
def sub(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:60]); s = s.replace(old, new)
sub('''    T = len(events); out, above = [], None''', '''    T = len(events); above = None''')
sub('''    if len(sure) < 8:
        return out, code''', '''    if len(sure) < 8:
        return code''')
sub('''        if len(ticks) >= 8:
            out.append((slot, level, ticks, None))
    return out, code''', '''        if len(ticks) >= 8:
            yield "level", (slot, level, ticks)                 # this level is written (timing_steps finishes its chart; no answer is read)
    return code''')
sub('''    hardest level. Returns [(difficulty, level, positions in 48ths of a beat, None)], hardest first, and the style code."""''',
    '''    hardest level. After each level it has written it says ("level", (difficulty, level, positions in 48ths of a beat)) -
    not a network request: timing_steps takes it and answers nothing. Returns the style code."""''')
compile(s, "src/generate.py", "exec")
if "--dry" not in sys.argv:
    p.write_text(s); print("generate.py patched")
else:
    print("dry run fine")
