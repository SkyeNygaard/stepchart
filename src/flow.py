"""Chart critic: the things step artists say make a chart good, turned into numbers.

  python src/flow.py [charts=120] [device=cpu] [split] [jack bias] [jump bias] [arrow model]
                                                  official charts: human arrows vs our arrow model on the same step positions
                                                  (defaults: test charts and the generator's settings in runs/meta.json)
  python src/flow.py songs/<Title>                the same numbers for every level of a generated song

From community charting guides (see README, "What chart writers say"):
  - feet alternate; the same foot twice in a row on different panels in a fast passage (a "double step") is a mistake
  - a crossed-over leg (left foot on the right panel or the reverse) is a big move, used on purpose and never left
    twisted backwards (left foot on Right while right foot is on Left)
  - jumps do not belong in the middle of fast runs
  - repeated sounds get repeated movements: when a bar repeats an earlier bar, its arrows repeat too (or mirror)

Feet are not written in a chart, so they are inferred: of all ways to assign a foot to every step, take the one with the
fewest awkward moves (dynamic programming over where each foot is standing), then count what awkwardness is left.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np

FAST = 0.25          # seconds; steps closer together than this cannot be repositioned for freely
COST = dict(double=3.0, slow_double=0.3, jack=0.5, crossed=1.0, backwards=5.0)


def feet(t, state):
    """t [n] step times, state [n, 4] (0 nothing, 1 tap, 2 hold start; panels Left Down Up Right).
    Returns counts over the least-awkward footing: single steps, fast double steps, crossed steps, backwards steps,
    fast jacks (same panel, same foot), jumps, jumps squeezed between fast neighbours, steps taken by the left foot."""
    events = [(float(tt), tuple(np.flatnonzero(s > 0))) for tt, s in zip(t, state) if (s > 0).any()]
    INF = 1e9
    best = {(0, 3, 2): (0.0, None, None)}                       # (left foot panel, right foot panel, foot used last) -> cost, previous key, tag
    trail = []
    prev_t = -1e9
    for tt, panels in events:
        dt, new = tt - prev_t, {}
        for (L, R, last), (c, _, _) in best.items():
            if len(panels) >= 2:                                # jump: left foot takes the left-most panel (both ways for Down+Up)
                a, b = panels[0], panels[-1]
                for nl, nr in ({(a, b), (b, a)} if (a, b) == (1, 2) else {(a, b)}):
                    k = (nl, nr, 2)
                    if c < new.get(k, (INF,))[0]:
                        new[k] = (c, (L, R, last), "jump")
                continue
            p = panels[0]
            for f in (0, 1):
                nl, nr = (p, R) if f == 0 else (L, p)
                if nl == nr:
                    continue
                cost, tag = c, "step"
                if last == f:
                    if (L, R)[f] == p:
                        cost += COST["jack"] if dt < FAST else 0; tag = "jack" if dt < FAST else "step"
                    else:
                        cost += COST["double"] if dt < FAST else COST["slow_double"]; tag = "double" if dt < FAST else "step"
                crossed, backwards = nl == 3 or nr == 0, nl == 3 and nr == 0
                cost += COST["crossed"] * crossed + COST["backwards"] * backwards
                tag += "+backwards" if backwards else "+crossed" if crossed else ""
                tag += "+left" if f == 0 else ""
                k = (nl, nr, f)
                if cost < new.get(k, (INF,))[0]:
                    new[k] = (cost, (L, R, last), tag)
        trail.append(new); best = new; prev_t = tt
    n = dict(single=0, double=0, crossed=0, backwards=0, jack=0, jump=0, jump_in_run=0, left=0)
    k = min(best, key=lambda x: best[x][0]) if best else None
    for i in range(len(trail) - 1, -1, -1):
        _, prev, tag = trail[i][k]
        if tag == "jump":
            n["jump"] += 1
            if 0 < i < len(events) - 1 and events[i][0] - events[i - 1][0] < FAST and events[i + 1][0] - events[i][0] < FAST:
                n["jump_in_run"] += 1
        else:
            n["single"] += 1
            for name in ("double", "crossed", "backwards", "jack", "left"):
                n[name] += name in tag
        k = prev
    return n


def repeats(beat, state, aud=None):
    """Bars (4 beats) with at least 3 steps, each compared with an earlier bar that has exactly the same rhythm: are the
    arrows identical, or the left-right mirror image?
    Without aud: the nearest such bar 1, 2, 4 or 8 bars back. Returns (bars compared, identical, mirrored).
    With aud ([steps, k], a description of the sound at each step): the earlier bar, at least 2 bars back, that sounds
    most like it. Returns a list of (how alike they sound, -1..1; identical; mirrored), one per bar compared."""
    bars = {}
    for i, (b, s) in enumerate(zip(beat, state)):
        if (s > 0).any():
            bars.setdefault(int(np.floor(b / 4 + 1e-6)), []).append((int(round((b % 4) * 48)) % 192, tuple(int(v > 0) for v in s), i))
    flip = lambda a: (a[3], a[1], a[2], a[0])                    # left and right swapped, up and down kept
    rhythm, arrows = (lambda rows: [r[0] for r in rows]), (lambda rows: [r[1] for r in rows])
    verdict = lambda old, new: (arrows(old) == arrows(new), [flip(x) for x in arrows(old)] == arrows(new) and arrows(old) != arrows(new))
    if aud is None:
        n = same = mirror = 0
        for i, rows in bars.items():
            for back in (1, 2, 4, 8) if len(rows) >= 3 else ():
                other = bars.get(i - back)
                if other and rhythm(other) == rhythm(rows):
                    v = verdict(other, rows); n += 1; same += v[0]; mirror += v[1]
                    break
        return n, same, mirror
    from arrows import reference_steps
    ref, sim = reference_steps(np.asarray(beat), aud)
    out = []
    for rows in bars.values():
        k = [r[2] for r in rows]
        if len(rows) >= 3 and ref[k[0]] >= 0:
            old = [tuple(int(v > 0) for v in state[ref[i]]) for i in k]
            out.append((float(sim[k[0]]), old == arrows(rows), [flip(x) for x in old] == arrows(rows) and old != arrows(rows)))
    return out


def critique(t, beat, state, aud=None):
    f = feet(t, state); n, same, mirror = repeats(beat, state)
    by_sound = {}
    for sim, same_a, mirror_a in (repeats(beat, state, aud) if aud is not None else []):
        by_sound.setdefault("sounds like an earlier bar" if sim >= 0.7 else "sounds unlike any earlier bar" if sim < 0.3 else "in between", []).append((same_a, mirror_a))
    per100 = lambda k: 100 * f[k] / max(f["single"], 1)
    return {"fast double steps per 100 steps": per100("double"), "crossed-leg steps per 100": per100("crossed"),
            "twisted-backwards steps per 100": per100("backwards"), "fast same-panel repeats per 100": per100("jack"),
            "jumps squeezed into fast runs, % of jumps": 100 * f["jump_in_run"] / max(f["jump"], 1),
            "left foot's share of steps, %": per100("left"),
            "repeated-rhythm bars with identical arrows, %": 100 * same / n if n else np.nan,
            "repeated-rhythm bars with mirrored arrows, %": 100 * mirror / n if n else np.nan,
            "bars that repeat an earlier bar's rhythm": n,
            **{f"bar {k}: {what} arrows, %": 100 * np.mean([v[i] for v in vs]) for k, vs in sorted(by_sound.items()) for i, what in ((0, "identical"), (1, "mirrored"))},
            **{f"bar {k}: bars per chart": len(vs) for k, vs in sorted(by_sound.items())}}


def from_notes(d, c):
    """A chart read back from a .sm file (d = preview.chart_json(...), c = one of d["charts"]) -> step times, beat positions, panel states."""
    bt = np.array([b[0] for b in d["beats"]]); ts = np.array(sorted({n[0] for n in c["notes"]})); state = np.zeros((len(ts), 4), int)
    for n in c["notes"]:
        state[np.searchsorted(ts, n[0]), n[1]] = 2 if n[3] > n[0] else 1
    return ts, np.interp(ts, bt, np.arange(len(bt))), state


def demo():
    one = lambda p: [int(i == p) for i in range(4)]
    seq = lambda ps, gap=0.15: (np.arange(len(ps)) * gap, np.array([one(p) for p in ps]))
    assert feet(*seq([0, 1, 2, 3]))["double"] == 0 and feet(*seq([0, 1, 2, 3]))["crossed"] == 0          # staircase: plain alternation
    f = feet(*seq([0, 1, 3, 1, 0])); assert f["crossed"] >= 1 and f["double"] == 0 and f["backwards"] == 0, f   # crossover that resolves
    f = feet(*seq([0, 1, 3, 0])); assert f["double"] == 1 and f["backwards"] == 0, f                  # would end twisted backwards: a double step instead
    assert feet(*seq([0, 1, 3, 0], gap=0.6))["double"] == 0                                           # slow enough to reposition
    assert feet(*seq([2, 2, 2]))["jack"] == 2
    beat = np.array([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11.0]); st = np.array([one(p) for p in [0, 1, 2, 3, 0, 1, 2, 3, 3, 1, 2, 0]])
    assert repeats(beat, st) == (2, 1, 1), repeats(beat, st)
    from arrows import reference_steps                           # bar 3 repeats bar 0's rhythm and sound; bar 1 has another rhythm
    rng = np.random.default_rng(0); A, B = rng.normal(size=(4, 5)), rng.normal(size=(4, 5))
    ref, sim = reference_steps(np.array([0, 1, 2, 3, 4, 6, 8, 9, 10, 11, 12, 13, 14, 15.0]), np.concatenate([A, rng.normal(size=(2, 5)), B, A + 0.01]))
    assert ref.tolist() == [-1] * 6 + [0, 1, 2, 3] * 2 and sim[6] < 0.5 < 0.99 < sim[10], (ref, sim)
    print("flow.py self-check passed")


if __name__ == "__main__":
    demo()
    arg = sys.argv[1] if len(sys.argv) > 1 else "120"
    rows = {}
    if not arg.isdigit():                                       # a generated song folder: every level
        from preview import chart_json
        d = chart_json(next(pathlib.Path(arg).glob("*.sm")))
        for c in d["charts"]:
            rows[f"level {c['meter']}"] = [critique(*from_notes(d, c))]
    else:
        import math, pickle, torch
        from arrows import Charts, write_arrows_many, step_audio, load_model
        meta = __import__("json").load(open("runs/meta.json")); dev = torch.device(sys.argv[2] if len(sys.argv) > 2 else "cpu")
        opt = dict(zip(("split", "jack", "jump", "model", "ref"), sys.argv[3:]))   # defaults: test charts, the generator's own settings; ref=off blanks the "last time" input
        jack, jump = float(opt.get("jack", meta.get("jack_bias", 0.0))), float(opt.get("jump", meta.get("jump_bias", 0.0)))
        gold = {s["id"] for s in pickle.load(open("data/index.pkl", "rb")) if s.get("gold")}
        te = Charts(opt.get("split", "test"), augment=False); model = load_model(opt.get("model", meta["arrows"]), dev)
        items = [x for x in te.items if x[0]["song"] in gold and x[1] >= 1 and len(x[0]["t"]) >= 60]
        pick = [items[i] for i in np.random.default_rng(0).permutation(len(items))[: int(arg)]]
        auds = [step_audio(np.load(f"data/feat/{arr['song']}.npy", mmap_mode="r"), np.round(arr["t"] * 100).astype(int) + arr["lag"]) for arr, *_ in pick]
        outs = write_arrows_many(model, [dict(t=arr["t"], beat=arr["beat"], slot=slot, style=style, nps=math.exp(lognps), audio=aud, pack=arr["pack"], meter=arr["meter"],
                                              seed=j, sty=(10 * arr["jump_share"], 10 * arr["hold_share"], 1), no_ref=opt.get("ref") == "off") for j, ((arr, slot, style, lognps), aud) in enumerate(zip(pick, auds))],
                                 dev, jump_bias=jump, jack_bias=jack)
        print(f"arrow model {opt.get('model', meta['arrows'])}, {opt.get('split', 'test')} charts, jack bias {jack}, jump bias {jump}" + (", 'last time' input blanked" if opt.get("ref") == "off" else ""))
        for (arr, slot, style, lognps), aud, out in zip(pick, auds, outs):
            group = "Easy-Medium" if slot < 3 else "Hard-Challenge"
            h = critique(arr["t"], arr["beat"], arr["state"], aud); h["jumps, % of steps"] = 100 * arr["jump_share"]
            ob = np.array([b for b, _, _ in out]); st = np.array([x for _, x, _ in out]); same_steps = len(out) == len(arr["t"])   # sound per step only lines up if every step was written
            o = critique(np.interp(ob, arr["beat"], arr["t"]), ob, st, aud if same_steps else None); o["jumps, % of steps"] = 100 * float(((st > 0).sum(1) >= 2).mean())
            rows.setdefault(f"{group}, human", []).append(h); rows.setdefault(f"{group}, ours", []).append(o)
    keys = sorted({k for v in rows.values() for r in v for k in r}, key=lambda k: (k.startswith("bar "), k))
    print(f"{'':62s}" + "".join(f"{k:>24s}" for k in rows))
    for key in keys:
        print(f"{key:62s}" + "".join(f"{np.nanmean([r.get(key, np.nan) for r in v]):24.1f}" for v in rows.values()))
    print("charts:".ljust(62) + "".join(f"{len(v):24d}" for v in rows.values()))
