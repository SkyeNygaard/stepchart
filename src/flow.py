"""Chart critic: the things step artists say make a chart good, turned into numbers.

  python src/flow.py [charts=120] [device=cpu] [split] [jack bias] [jump bias] [arrow model]
                                                  official charts: human arrows vs our arrow model on the same step positions
                                                  (defaults: test charts and the generator's settings in runs/meta.json)
  python src/flow.py songs/<Title>                the same numbers for every level of a generated song
  python src/flow.py judge runs/endtoend_test.json   how well a judge can tell our whole charts from human ones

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
    Without aud: the nearest such bar 1, 2, 4 or 8 bars back. Returns (bars compared, identical, mirrored, of them bars with
    a jump or freeze, of those with the jumps and freezes on the same steps as in the earlier bar - whatever the panels).
    With aud ([steps, k], a description of the sound at each step): the earlier bar, at least 2 bars back, that sounds
    most like it. Returns a list of (how alike they sound, -1..1; identical; mirrored), one per bar compared."""
    bars = {}
    for i, (b, s) in enumerate(zip(beat, state)):
        if (s > 0).any():
            bars.setdefault(int(np.floor(b / 4 + 1e-6)), []).append((int(round((b % 4) * 48)) % 192, tuple(int(v > 0) for v in s), i, (min(int((s > 0).sum()), 2), bool((s == 2).any()))))
    flip = lambda a: (a[3], a[1], a[2], a[0])                    # left and right swapped, up and down kept
    rhythm, arrows = (lambda rows: [r[0] for r in rows]), (lambda rows: [r[1] for r in rows])
    verdict = lambda old, new: (arrows(old) == arrows(new), [flip(x) for x in arrows(old)] == arrows(new) and arrows(old) != arrows(new))
    if aud is None:
        n = same = mirror = marked = shape = 0; kinds = lambda rows: [r[3] for r in rows]
        for i, rows in bars.items():
            for back in (1, 2, 4, 8) if len(rows) >= 3 else ():
                other = bars.get(i - back)
                if other and rhythm(other) == rhythm(rows):
                    v = verdict(other, rows); n += 1; same += v[0]; mirror += v[1]
                    if any(k != (1, False) for k in kinds(rows)):
                        marked += 1; shape += kinds(other) == kinds(rows)
                    break
        return n, same, mirror, marked, shape
    from arrows import reference_steps
    ref, sim = reference_steps(np.asarray(beat), aud)
    out = []
    for rows in bars.values():
        k = [r[2] for r in rows]
        if len(rows) >= 3 and ref[k[0]] >= 0:
            old = [tuple(int(v > 0) for v in state[ref[i]]) for i in k]
            out.append((float(sim[k[0]]), old == arrows(rows), [flip(x) for x in old] == arrows(rows) and old != arrows(rows)))
    return out


def texture(t, beat, state):
    """Rhythm and layout habits that have nothing to do with feet: note values, fast runs, rests, accents, the ending."""
    used = state > 0; jump = used.sum(1) >= 2; pos = np.round(np.asarray(beat) * 48).astype(int); gap = np.diff(pos) / 48
    sub = pos % 48
    def longest(mask):                                          # longest run of consecutive True
        best = cur = 0
        for m in mask:
            cur = cur + 1 if m else 0; best = max(best, cur)
        return best
    fast = gap <= 0.26; in_run = np.zeros(len(gap), bool); i = 0
    while i < len(fast):
        j = i
        while j < len(fast) and fast[j]:
            j += 1
        if j - i >= 4:
            in_run[i:j] = True
        i = max(j, i + 1)
    bars = np.bincount((pos - pos.min()) // 192) if len(pos) else np.zeros(1)
    single = used.sum(1) == 1; p = used[single].argmax(1)
    by_bar = {}                                                 # the stock of bar-long rhythms this chart draws on
    for q in pos:
        by_bar.setdefault(int(q) // 192, []).append(int(q) % 192)
    pats = [tuple(v) for v in by_bar.values() if len(v) >= 2]; count = {}
    for pt in pats:
        count[pt] = count.get(pt, 0) + 1
    per_bar = np.bincount((pos - pos.min()) // 192).astype(float) if len(pos) else np.zeros(1)
    per_bar = per_bar[:max(len(per_bar) - 1, 1)]               # the last bar is usually cut short
    ac = lambda lag: float(np.corrcoef(per_bar[:-lag], per_bar[lag:])[0, 1]) if len(per_bar) > lag + 4 and per_bar.std() > 0 else np.nan
    return {"steps per bar: spread from bar to bar (std / mean)": float(per_bar.std() / max(per_bar.mean(), 1e-6)),
            "steps per bar: how alike a bar is to the next bar (-1..1)": ac(1), "steps per bar: how alike a bar is to the one 2 bars on (-1..1)": ac(2),
            "bars with exactly as many steps as the bar before, %": 100 * float(np.mean(np.diff(per_bar) == 0)) if len(per_bar) > 1 else np.nan,
            "steps per bar: how alike a bar is to the one 4 bars on (-1..1)": ac(4), "steps per bar: change from one bar to the next (mean, steps)": float(np.abs(np.diff(per_bar)).mean()) if len(per_bar) > 1 else 0.0,
            "bars filled by the chart's 4 favourite bar rhythms, %": 100 * sum(sorted(count.values())[-4:]) / max(len(pats), 1),
            "different bar rhythms per 100 bars": 100 * len(count) / max(len(pats), 1),
            "on quarter notes, %": 100 * np.mean(sub == 0), "on 8th notes, %": 100 * np.mean(sub == 24), "on 16th notes, %": 100 * np.mean(np.isin(sub, (12, 36))),
            "on triplet or swung positions, %": 100 * np.mean(~np.isin(sub, (0, 12, 24, 36))),
            "longest run of 16ths or faster, steps": longest(fast) + 1 if len(gap) else 0, "steps inside runs of 5+ fast steps, %": 100 * in_run.mean() if len(gap) else 0,
            "longest run of 8ths or faster, steps": longest(gap <= 0.51) + 1 if len(gap) else 0,
            "rests of 2+ beats, per 100 beats": 100 * np.sum(gap >= 2) / max((pos[-1] - pos[0]) / 48, 1), "longest rest, beats": float(gap.max()) if len(gap) else 0,
            "busiest bar vs average bar": float(bars.max() / max(bars.mean(), 1e-6)),
            "jumps on the first beat of a bar, % of jumps": 100 * np.mean((pos % 192 == 0)[jump]) if jump.any() else np.nan,
            "bars that open with a jump, %": 100 * np.mean(jump[pos % 192 == 0]) if (pos % 192 == 0).any() else np.nan,
            "last step is a jump or a hold, %": 100 * float(jump[-1] or (state[-1] == 2).any()),
            "holds, % of steps": 100 * np.mean((state == 2).any(1)),
            "back-and-forth between two panels (A-B-A), % of steps": 100 * np.mean((p[2:] == p[:-2]) & (p[1:-1] != p[2:])) if len(p) > 2 else np.nan,
            "four different panels in four steps, %": 100 * np.mean([len(set(p[i:i + 4])) == 4 for i in range(len(p) - 3)]) if len(p) > 3 else np.nan}


def critique(t, beat, state, aud=None):
    f = feet(t, state); n, same, mirror, marked, shape = repeats(beat, state)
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
            "repeated-rhythm bars: jumps and freezes on the same steps, %": 100 * shape / marked if marked else np.nan,
            "bars that repeat an earlier bar's rhythm": n, **texture(t, beat, state),
            **{f"bar {k}: {what} arrows, %": 100 * np.mean([v[i] for v in vs]) for k, vs in sorted(by_sound.items()) for i, what in ((0, "identical"), (1, "mirrored"))},
            **{f"bar {k}: bars per chart": len(vs) for k, vs in sorted(by_sound.items())}}


def music_fit(t, events, arc, win=10):
    """How a chart sits on its song - the part of quality the other measures cannot see, because they never hear it.
    t: step times in seconds; events [frames]: something audibly starts here (generate.audible); arc [frames]: the
    song's intensity (generate.intensity). Returns the share of steps on a sound start, how closely the number of steps
    per `win` seconds follows the intensity (-1..1), and how much that number varies (std / mean)."""
    t = np.unique(np.asarray(t, float)); fr = np.clip(np.round(t * 100).astype(int), 0, len(events) - 1)
    a, b = int(t[0] // win), int(t[-1] // win) + 1
    n = np.array([((t >= k * win) & (t < (k + 1) * win)).sum() for k in range(a, b)], float)
    i = np.array([arc[k * win * 100:(k + 1) * win * 100].mean() if k * win * 100 < len(arc) else np.nan for k in range(a, b)]); ok = ~np.isnan(i)
    link = float(np.corrcoef(n[ok], i[ok])[0, 1]) if ok.sum() >= 5 and n[ok].std() > 0 and i[ok].std() > 0 else np.nan
    run = cur = 0                                               # stamina in seconds, so a chart on a half-tempo grid is not misread (generate.stamina)
    for f in np.diff(t) < 0.17:
        cur = cur + 1 if f else 0; run = max(run, cur)
    return {"steps on an audible sound start, %": 100 * float(events[fr].mean()), "steps per 10 s follow the song's intensity (-1..1)": link,
            "steps per 10 s: spread (std / mean)": float(n.std() / max(n.mean(), 1e-6)),
            "longest run of steps under 0.17 s apart, steps": run + 1 if run else 0, "most steps in any 8 s": int((np.searchsorted(t, t + 8.0, "left") - np.arange(len(t))).max())}


def from_notes(d, c):
    """A chart read back from a .sm file (d = preview.chart_json(...), c = one of d["charts"]) -> step times, beat positions, panel states."""
    bt = np.array([b[0] for b in d["beats"]]); ts = np.array(sorted({n[0] for n in c["notes"]})); state = np.zeros((len(ts), 4), int)
    for n in c["notes"]:
        state[np.searchsorted(ts, n[0]), n[1]] = 2 if n[3] > n[0] else 1
    # times in the file are rounded, so the beat positions come back off by a hair; every position we write is a whole
    # 48th of a beat, so snap to that. (Without this a step exactly on a bar line was sometimes counted in the bar before,
    # and repeated rhythms in generated charts were undercounted - a measuring error that stood for a day.)
    return ts, np.round(np.interp(ts, bt, np.arange(len(bt))) * 48) / 48, state


def demo():
    one = lambda p: [int(i == p) for i in range(4)]
    seq = lambda ps, gap=0.15: (np.arange(len(ps)) * gap, np.array([one(p) for p in ps]))
    assert feet(*seq([0, 1, 2, 3]))["double"] == 0 and feet(*seq([0, 1, 2, 3]))["crossed"] == 0          # staircase: plain alternation
    f = feet(*seq([0, 1, 3, 1, 0])); assert f["crossed"] >= 1 and f["double"] == 0 and f["backwards"] == 0, f   # crossover that resolves
    f = feet(*seq([0, 1, 3, 0])); assert f["double"] == 1 and f["backwards"] == 0, f                  # would end twisted backwards: a double step instead
    assert feet(*seq([0, 1, 3, 0], gap=0.6))["double"] == 0                                           # slow enough to reposition
    assert feet(*seq([2, 2, 2]))["jack"] == 2
    beat = np.array([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11.0]); st = np.array([one(p) for p in [0, 1, 2, 3, 0, 1, 2, 3, 3, 1, 2, 0]])
    assert repeats(beat, st)[:3] == (2, 1, 1), repeats(beat, st)
    from arrows import reference_steps                           # bar 3 repeats bar 0's rhythm and sound; bar 1 has another rhythm
    rng = np.random.default_rng(0); A, B = rng.normal(size=(4, 5)), rng.normal(size=(4, 5))
    ref, sim = reference_steps(np.array([0, 1, 2, 3, 4, 6, 8, 9, 10, 11, 12, 13, 14, 15.0]), np.concatenate([A, rng.normal(size=(2, 5)), B, A + 0.01]))
    assert ref.tolist() == [-1] * 6 + [0, 1, 2, 3] * 2 and sim[6] < 0.5 < 0.99 < sim[10], (ref, sim)
    from arrows import echo_plan                                 # bars 0 and 1 share a rhythm, bar 2 differs, bar 3 = bar 1's rhythm two bars on
    eb = np.concatenate([np.arange(0, 8, 1.0), [8, 9.5, 10, 11.0], np.arange(12, 16, 1.0)])
    tg, md = echo_plan(eb, np.random.default_rng(0), mirror=1.0)
    assert tg.tolist() == [-1] * 4 + [0, 1, 2, 3] + [-1] * 4 + [4, 5, 6, 7] and md.tolist() == [0] * 4 + [1] * 4 + [0] * 4 + [1] * 4
    eb2 = np.concatenate([np.arange(0, 4, 1.0), [4, 5.5, 6, 7.0], [8, 9, 10.5, 11.0], np.arange(12, 16, 1.0)])     # bar 3 = bar 0's rhythm three bars on: no near bar, only the "far" one
    tg, md = echo_plan(eb2, np.random.default_rng(0), mirror=0.01, far=(np.array([-1] * 12 + [0, 1, 2, 3]), np.array([0.0] * 12 + [0.9] * 4)))   # (its draw is 0.0165: between mirror and 2 x mirror)
    assert tg.tolist() == [-1] * 12 + [0, 1, 2, 3] and md.tolist() == [0] * 12 + [1] * 4
    d = {"beats": [[round(0.5 * k + 0.0004, 3), 0] for k in range(20)]}       # a chart read back from a file: steps on every beat of bars 1 and 2
    t, b, st = from_notes(d, {"notes": [[round(0.5 * k + 0.0001, 4), 0, 4, 0] for k in range(4, 12)]})
    assert b.tolist() == list(range(4, 12)) and repeats(b, st)[0] == 1, b    # the second bar repeats the first: exactly one repeat
    ev = np.zeros(6000, bool); ev[::50] = True; arc = np.r_[np.full(3000, -1.0), np.full(3000, 1.0)]       # a minute of song: quiet half, loud half
    m = music_fit(np.r_[np.arange(0, 30, 2.0), np.arange(30, 60, 0.5)], ev, arc); assert m["steps on an audible sound start, %"] == 100 and m["steps per 10 s follow the song's intensity (-1..1)"] > 0.99
    assert music_fit(np.arange(0, 60, 0.5) + 0.03, ev, arc)["steps on an audible sound start, %"] == 0     # every step 30 ms late: none on a sound
    m = music_fit(np.r_[0, 1, 2, 2.1, 2.2, 2.3, 5, 20], ev, arc); assert m["longest run of steps under 0.17 s apart, steps"] == 4 and m["most steps in any 8 s"] == 7
    print("flow.py self-check passed")


def judge(path):
    """How human do our charts look? Reads a whole-pipeline test (src/endtoend.py writes runs/endtoend_<split>.json: for
    every chart all of this file's measures, for the human chart and for ours) and trains a judge - boosted trees - to
    tell the two apart from those measures. Scored on songs the judge was not fitted on (5 rounds).
    Returns (the judge's hit rate as an area-under-curve: 0.5 = cannot tell them apart, 1.0 = always can;
             per measure: how well that measure alone separates them, human mean, our mean)."""
    import json
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import GroupKFold
    rows = [r for r in json.load(open(path))["charts"] if r.get("critic")]
    keys = sorted(k for k in rows[0]["critic"]["human"] if "bars per chart" not in k and "in between" not in k)
    X = np.array([[r["critic"][w].get(k, np.nan) for k in keys] + [r["slot"]] for r in rows for w in ("human", "gen")], float)
    y = np.array([w == "gen" for r in rows for w in ("human", "gen")]); g = np.array([r["id"] for r in rows for _ in range(2)])
    prob = np.zeros(len(y))
    for tr, te in GroupKFold(5).split(X, y, g):
        prob[te] = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06, max_leaf_nodes=8, l2_regularization=1.0, random_state=0).fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
    alone = []
    for j, k in enumerate(keys):
        ok = ~np.isnan(X[:, j])
        a = roc_auc_score(y[ok], X[ok, j]) if ok.sum() > 20 and len(set(y[ok])) == 2 else 0.5
        alone.append((max(a, 1 - a), k, float(np.nanmean(X[~y, j])), float(np.nanmean(X[y, j]))))
    slot = X[:, -1]
    return {"all": roc_auc_score(y, prob), "Beginner-Medium": roc_auc_score(y[slot < 3], prob[slot < 3]), "Hard-Challenge": roc_auc_score(y[slot >= 3], prob[slot >= 3])}, sorted(alone, reverse=True)


if __name__ == "__main__":
    demo()
    if len(sys.argv) > 2 and sys.argv[1] == "judge":
        for path in sys.argv[2:]:
            auc, alone = judge(path)
            print(f"{path}: a judge tells our charts from human ones with hit rate {auc['all']:.3f} (0.5 = cannot tell, 1 = always); "
                  f"Beginner-Medium {auc['Beginner-Medium']:.3f}, Hard-Challenge {auc['Hard-Challenge']:.3f}")
            for a, k, h, o in alone[:10]:
                print(f"    {a:.2f}  {k:58s} human {h:7.1f}   ours {o:7.1f}")
        sys.exit(0)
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
        opt = dict(zip(("split", "jack", "jump", "model", "ref", "mirror", "copy"), sys.argv[3:]))   # defaults: test charts, the generator's own settings; ref=off blanks the "last time" input
        jump = float(opt.get("jump", meta.get("jump_bias", 0.0)))      # ("jack" and "copy" keep their places on the command line; both dials are gone)
        gold = {s["id"] for s in pickle.load(open("data/index.pkl", "rb")) if s.get("gold")}
        te = Charts(opt.get("split", "test"), augment=False); model = load_model(opt.get("model", meta["arrows"]), dev)
        items = [x for x in te.items if x[0]["song"] in gold and x[1] >= 1 and len(x[0]["t"]) >= 60]
        pick = [items[i] for i in np.random.default_rng(0).permutation(len(items))[: int(arg)]]
        auds = [step_audio(np.load(f"data/feat/{arr['song']}.npy", mmap_mode="r"), np.round(arr["t"] * 100).astype(int) + arr["lag"]) for arr, *_ in pick]
        outs = write_arrows_many(model, [dict(t=arr["t"], beat=arr["beat"], slot=slot, style=style, nps=math.exp(lognps), audio=aud, pack=arr["pack"], meter=arr["meter"],
                                              seed=j, sty=(10 * arr["jump_share"], 10 * arr["hold_share"], 1), no_ref=opt.get("ref") == "off") for j, ((arr, slot, style, lognps), aud) in enumerate(zip(pick, auds))],
                                 dev, jump_bias=jump, mirror=float(opt.get("mirror", meta.get("echo_mirror", 0.0))))
        print(f"arrow model {opt.get('model', meta['arrows'])}, {opt.get('split', 'test')} charts, jump bias {jump}, mirror {opt.get('mirror', meta.get('echo_mirror', 0.0))}" + (", 'last time' input blanked" if opt.get("ref") == "off" else ""))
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
