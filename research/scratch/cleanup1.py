"""One-time edit (11-17, cleanup branch): remove rules that are switched off. Nothing here may change what the generator
writes with today's settings or with the settings to be adopted (checked by ident_cpu.py). Removed:
  the reward for keeping the easier level's steps (bars_keep, bars_keep_fair) - only models before b3 used it
  the rhythm critic that picks among drafts (bars_critic, bars_critic_keep)
  the "aim" input and the mix-level fourth input at generation - both belong to rejected networks (b10*)
  the penalty on re-hitting a panel (jack_bias), exact copies of a returning bar (echo_copy)
  the freeze-length patches on the arrow network's own guess (hold_temp, hold_fit, hold_fit_easy)"""
import pathlib, re
def edit(path, pairs, regex=()):
    p = pathlib.Path(path); s = p.read_text()
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:70], s.count(a)); s = s.replace(a, b)
    for a, b in regex:
        s, n = re.subn(a, b, s, flags=re.M); assert n == 1, (path, a[:70], n)
    p.write_text(s)

edit("src/generate.py", [
    ("""builds on an easier one). Older models are instead rewarded for each step of the
    level below that they keep (meta "bars_keep", per step; 0 = levels are written independently): by hand that either
    made hard charts run on in sixteenths or made them square. The song""", """builds on an easier one). The song"""),
    ("""feats=bars.position_feats(probs[level], z, fr, P, low)""", """feats=bars.position_feats(probs[level], z, fr, P)"""),
    (""", keep_fair=meta.get("bars_keep_fair", False),""", ""","""),
    ("""keep=None if linked else above, keep_weight=meta.get("bars_keep", 0.5), """, ""),
    (""" in ("level", "feel") and "aim" not in stock:""", """ in ("level", "feel"):"""),
    ("""    echo = dict(mirror=meta.get("echo_mirror", 0.0), copy=meta.get("echo_copy", 0.0), down_jump""", """    echo = dict(mirror=meta.get("echo_mirror", 0.0), down_jump"""),
    ("""# bars that mirror / repeat a recent bar (arrows.echo_plan); jumps on bar starts""", """# bars that mirror a recent bar or take its shape (arrows.echo_plan); jumps on bar starts"""),
    ("""    out = yield from arrow_steps([ch(i) for i in idx], jump_bias=meta.get("jump_bias", 0.0), jack_bias=meta.get("jack_bias", 0.0), **echo)""",
     """    out = yield from arrow_steps([todo[i] for i in idx], jump_bias=meta.get("jump_bias", 0.0), **echo)"""),
    ("""arrow_steps([dict(ch(idx[k]), seed=""", """arrow_steps([dict(todo[idx[k]], seed="""),
    ("""hold_bias=-0.6 * attempt, jack_bias=meta.get("jack_bias", 0.0), **echo)""", """hold_bias=-0.6 * attempt, **echo)"""),
    ("""_CRITIC = {}\n\n\n""", "\n\n"),
], regex=[
    (r"^    low = bars\.level_below\(mel, T\) if \"C\" in stock.*\n", ""),
    (r"^        if \"aim\" in stock:.*\n            chart\[\"below\"\] = np\.concatenate\(\[chart\[\"below\"\], np\.full\(\(nu, 1\), float\(stock\[\"aim\"\].*\n", ""),
    (r"^        if meta\.get\(\"bars_critic\"\) and len\(pats\) > 1:.*\n            few = near\[:meta\.get\(\"bars_critic_keep\", 4\)\]\n            above = pats\[int\(few\[critic_pick\(.*\n", ""),
    (r"^def critic_pick\(name, drafts, feats, arc, b0, level, slot\):\n(?:    .*\n)+\n\n", ""),
    (r"^    echo\[\"hold_temp\"\] = .*\n    echo\[\"hold_fit\"\] = .*\n", ""),
    (r"^    easy = meta\.get\(\"hold_fit_easy\"\).*\n    ch = lambda i: .*\n", ""),
])
edit("src/bars.py", [
    ("""(masks: the positions the chart may use), keep [bars] with keep_weight (positions it is rewarded for using, per step) and""", """(masks: the positions the chart may use) and"""),
    ("""    P = charts[0]["feats"].shape[1] if charts else 16; six = sum(1 << (k * (P // 16)) for k in range(16))     # the sixteenth-note positions
    on16, off16 = pop(vp & six).astype(np.float64), pop(vp & ~six).astype(np.float64)
""", """    P = charts[0]["feats"].shape[1] if charts else 16
"""),
], regex=[
    (r"^            if charts\[j\]\.get\(\"keep\"\) is not None:.*\n                kept = .*\n                if charts\[j\]\.get\(\"keep_fair\"\):.*\n                    k = int\(charts\[j\]\[\"keep\"\]\[i\]\).*\n                    kept -= .*\n                lg \+= charts\[j\]\.get\(\"keep_weight\", 0\.5\) \* kept\n", ""),
])
edit("src/arrows.py", [
    ("""JACK = 0.25           # seconds: hitting the same panel again sooner than this is a "jack" (same number as the critic's FAST)\n""", ""),
    ("""def echo_plan(beat, rng, mirror=0.0, copy=0.0, far=None, shape=0.0):""", """def echo_plan(beat, rng, mirror=0.0, far=None, shape=0.0):"""),
    ("""        with this rhythm, likeness at least 0.7 - with chance `copy` it repeats that bar and with chance `mirror` it
        mirrors it (a returning section gets its arrows back);""", """        with this rhythm, likeness at least 0.7 - with chance `mirror` it mirrors that bar (exact copies were tried and
        overshot: 8.2% of such bars against 6.6% in human charts);"""),
    ("""    Returns (for every step the earlier step it echoes, or -1; 1 = mirror it, 2 = copy it, 3 = same shape, 0 = free).\"\"\"""", """    Returns (for every step the earlier step it echoes, or -1; 1 = mirror it, 3 = same shape, 0 = free).\"\"\""""),
    ("""    if n == 0 or mirror + copy + shape <= 0:""", """    if n == 0 or mirror + shape <= 0:"""),
    ("""        elif far is not None and far[0][a] >= 0 and far[1][a] >= 0.7 and mirror <= u < 2 * mirror + copy:
            target[a:b] = far[0][a:b]; mode[a:b] = 2 if u < mirror + copy else 1""", """        elif far is not None and far[0][a] >= 0 and far[1][a] >= 0.7 and mirror <= u < 2 * mirror:
            target[a:b] = far[0][a:b]; mode[a:b] = 1"""),
    ("""jump_bias=0.0, hold_bias=0.0, jack_bias=0.0, mirror=0.0, copy=0.0, down_jump=0.0, shape=(0.0, 0.0), inst=(0.0, 0.0, 0.0, 0.0, 0.0), hold_temp=1.0, hold_fit=None, hold_model=None):""",
     """jump_bias=0.0, hold_bias=0.0, mirror=0.0, down_jump=0.0, shape=(0.0, 0.0), inst=(0.0, 0.0, 0.0, 0.0, 0.0), hold_model=None):"""),
    ("""    hold_model: the freeze-length network's weights (src/holdlen.py). Given, every freeze length comes from it and the
    arrow model's own length guess, hold_fit and hold_temp are not used.
""", """    hold_model: the freeze-length network's weights (src/holdlen.py). Given, every freeze length comes from it; without
    it the arrow model's own length guess is drawn plainly (it ends a freeze exactly on the next step 25% of the time,
    human charts 51%; two patches on that guess were each recognised by a critic and are gone).
"""),
    ("""    mirror, copy: chance that a bar repeating a recent bar's rhythm mirrors / repeats that bar's arrows (echo_plan).""", """    mirror: chance that a bar repeating a recent bar's rhythm mirrors that bar's arrows (echo_plan)."""),
    ("""1]), mirror, copy, far=r, shape=shape[c["slot"] >= 3])""", """1]), mirror, far=r, shape=shape[c["slot"] >= 3])"""),
    ("""                want = state[j][echo[j][0][i]][[3, 1, 2, 0]] if echo[j][1][i] == 1 else state[j][echo[j][0][i]]""", """                want = state[j][echo[j][0][i]][[3, 1, 2, 0]]      # (left and right swapped: its mirror image)"""),
    ("""                        pr = softmax(dl[q, p].astype(np.float64) / hold_temp)
""", """                        pr = softmax(dl[q, p].astype(np.float64))
"""),
], regex=[
    (r"^    hold_fit = \(on, past\): a hold's length chances.*\n(?:    .*\n)*?    jack_bias: subtracted from.*\n    panel\. Writing from its own output.*\n", ""),
    (r"^            if jack_bias and i and .*\n                lg\[TOK_PANELS\[:, int\(state\[j\]\[i - 1\]\.argmax\(\)\)\] > 0\] -= jack_bias\n", ""),
    (r"^                        fit = charts\[j\]\.get\(\"hold_fit\", hold_fit\).*\n                        if fit is not None and i \+ 1 < n\[j\]:.*\n                            gap = bj\[i \+ 1\] - bj\[i\]; pr = pr \* np\.where.*\n", ""),
])
edit("src/critic.py", [("""kw = dict(jump_bias=meta["jump_bias"], jack_bias=meta["jack_bias"], mirror=meta["echo_mirror"], copy=meta["echo_copy"], down_jump=meta["down_jump"],""", """kw = dict(jump_bias=meta["jump_bias"], mirror=meta["echo_mirror"], down_jump=meta["down_jump"],"""),
                        ("""shape=tuple(meta["echo_shape"]), hold_temp=meta.get("hold_temp", 1.0), hold_fit=meta.get("hold_fit"), hold_model=""", """shape=tuple(meta["echo_shape"]), hold_model=""")])
edit("src/export_onnx.py", [("""    kw = dict(jump_bias=meta.get("jump_bias", 0.0), jack_bias=meta.get("jack_bias", 0.0))""", """    kw = dict(jump_bias=meta.get("jump_bias", 0.0))""")])
edit("src/flow.py", [
    ("""        jack, jump = float(opt.get("jack", meta.get("jack_bias", 0.0))), float(opt.get("jump", meta.get("jump_bias", 0.0)))""", """        jump = float(opt.get("jump", meta.get("jump_bias", 0.0)))      # ("jack" and "copy" keep their places on the command line; both dials are gone)"""),
    ("""dev, jump_bias=jump, jack_bias=jack, mirror=float(opt.get("mirror", meta.get("echo_mirror", 0.0))), copy=float(opt.get("copy", meta.get("echo_copy", 0.0))))""", """dev, jump_bias=jump, mirror=float(opt.get("mirror", meta.get("echo_mirror", 0.0))))"""),
    (""" charts, jack bias {jack}, jump bias {jump}, mirror""", """ charts, jump bias {jump}, mirror"""),
])
edit("src/calibrate.py", [("""EXTRA = {"echo_mirror": 0.05, "echo_copy": 0.0,       #""", """EXTRA = {"echo_mirror": 0.05,                          # (was also "echo_copy": 0.0)  #"""),
                           ("""JACK_BIAS, JUMP_BIAS = 0.0, 0.1""", """JUMP_BIAS = 0.1"""),
                           (""""jump_bias": JUMP_BIAS, "jack_bias": JACK_BIAS, **EXTRA}""", """"jump_bias": JUMP_BIAS, **EXTRA}""")])
print("edited")
