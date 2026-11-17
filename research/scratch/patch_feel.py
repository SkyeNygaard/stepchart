"""Patch src/generate.py: choose each level's draft, and number each chart, by what it would FEEL like (NOTEBOOK 11-16,
10:55 pm). Both are settings, off unless asked for, so today's output is unchanged (identity check after applying):
  "bars_dial": "feel"   of the drafts the dial already writes, keep the one whose felt level (feel_level: busiest 8 s and
                        30 s, longest fast run, share of 16ths) is closest to the level asked - not the one whose step
                        count over the whole song is closest to an average
  "label": "feel"       a chart's number is its felt level, rounded (it may be above the level asked); as before a chart
                        that does not go above the last number kept is dropped
  "feel": [9 numbers]   the formula (research/scratch/fit_feel.py -> runs/feel.json)
  python research/scratch/patch_feel.py      (apply once; refuses if an anchor is not found exactly once)"""
import pathlib

def sub(path, pairs):
    p = pathlib.Path(path); s = p.read_text()
    for a, b in pairs:
        assert s.count(a) == 1, (path, s.count(a), a[:70])
        s = s.replace(a, b)
    p.write_text(s); print("patched", path)

sub("src/generate.py", [
("""def pick(conf, heard, n, cap):
""", '''def feel_level(t, six, w):
    """The level a chart feels like, from its hardest stretches (not rounded): w . [x, x^2, 1] with x = log of the busiest
    8 s and of the busiest 30 s (steps a second), log of the longest run of steps under FAST apart, and the share of
    steps on 16ths. t: step times in seconds, one per row (a jump counts once); six: per step, is it on a 16th.
    Fitted on official arcade charts (research/scratch/fit_feel.py): typical miss half a level."""
    o = np.argsort(t); t, six = np.asarray(t, float)[o], np.asarray(six, bool)[o]
    if len(t) < 2:
        return 1.0
    span = max(t[-1] - t[0], 1.0); most = lambda win: (np.searchsorted(t, t + win) - np.arange(len(t))).max() / min(win, span); run = best = 0
    for f in np.diff(t) < FAST:
        run = run + 1 if f else 0; best = max(best, run)
    x = np.array([np.log(most(8.0)), np.log(most(30.0)), np.log(best + 1), six.mean()])
    return float(np.r_[x, x ** 2, 1.0] @ np.asarray(w, float))


def pick(conf, heard, n, cap):
'''),
("""        if meta.get("bars_dial", "level") == "level" and "aim" not in stock:
""", """        if meta.get("bars_dial", "level") in ("level", "feel") and "aim" not in stock:
"""),
("""        above = pats[int(near[0])]    # (keeping the level's own draft whenever it is within 10% or 20% of the count changed nothing: 11-16)
""", """        if meta.get("bars_dial") == "feel" and len(pats) > 1:   # ... or closest in what the chart would feel like: on a full song with quiet
            felt = []                                           # stretches the count over the whole song says little about its hardest part
            for q in pats:
                tk = tick[((q[:, None] >> np.arange(P)) & 1).astype(bool).ravel()]
                felt.append(feel_level(grid.time_at(tk / TICKS), np.isin(tk % 48, (12, 36)), meta["feel"]) if len(tk) >= 8 else 0.0)
            near = np.argsort([abs(f - level) for f in felt], kind="stable")
        above = pats[int(near[0])]    # (keeping the level's own draft whenever it is within 10% or 20% of the count changed nothing: 11-16)
"""),
("""            real = min(level, max(level_of(per_second(t), meta), stamina_level(t, meta)))     # the harder of its density and its stamina
""", """            real = min(level, max(level_of(per_second(t), meta), stamina_level(t, meta)))     # the harder of its density and its stamina
            if meta.get("label") == "feel":                     # ... or the level it feels like (it may be above the level asked)
                real = int(np.clip(round(feel_level(t, np.isin(ticks % 48, (12, 36)), meta["feel"])), 1, 19))
"""),
("""        assert stamina(stream) == (6, 13)""", """        assert feel_level(np.arange(0, 60, 0.125), np.zeros(480, bool), [1, 1, 1, 1, 0, 0, 0, 0, 0]) > feel_level(np.arange(0, 60, 0.5), np.zeros(120, bool), [1, 1, 1, 1, 0, 0, 0, 0, 0])
        assert stamina(stream) == (6, 13)""")])
