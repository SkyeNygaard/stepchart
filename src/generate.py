"""Song file in, StepMania song folder out: one chart for every level the song can honestly carry (DDR style by default).

  python src/generate.py path/to/song.mp3 [--title T] [--artist A] [--out songs] [--style ddr_ac] [--seed 0] [--rhythm steps]

Needs only runs/ (timing model, rhythm chooser, arrow model and runs/meta.json), not the training data.
The work itself is chart_steps, which never runs a network (src/nets.py): make() answers its requests with PyTorch here,
the web page answers the same requests with ONNX Runtime in the browser. Torch is only imported to load the models.
"""
import argparse, json, math, pathlib, re, shutil, subprocess, sys, zlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np
from prep import decode, logmel
from beats import track_steps
import rhythm, cuts
from nets import drive, torch_runner
from place import beat_features, peaks, STYLES, FPS, NBEAT
from place3 import predict_steps, PACK_INDEX, load_model as load_placer
from arrows import arrow_steps, step_audio, load_model as load_arrows
from chart import tempo_map, snap, chart_rows, sm_text, onset_strength, sync_check, TICKS, SLOT_NAMES

# Largest share of a chart's steps that may land where nothing audibly starts, per difficulty. Measured on 900 well-made
# songs: human charters keep 91-93% of steps on an audible event however sparse the song is (88% Hard, 81% Challenge).
OFF_EVENT = [0.07, 0.07, 0.08, 0.12, 0.19]
GRID_STEP = [1.0, 0.5, 0.25, 0.25, 0.25]      # coarsest note spacing per difficulty, read off official DDR charts
                                               # (Beginner 99% quarter notes, Easy 99.5% quarter+8th, 16ths from Medium up)
READY = 2.0                                    # seconds before a chart's first arrow, so the player sees it coming
VOICE = 1.8                                    # loudness (hear.stems scale: against the whole mix) above which the separated "vocals" part
                                               # is a voice. Songs with a singer or rapper: typically 2.0-2.6 (37 songs); instrumental tracks:
                                               # 0.65-1.05, where that part is faint leakage of the lead instrument and a drumless breakdown
                                               # is something the timing model knows from dance-game music.
QUIET = -1.0                                   # the lowest the intensity curve goes: a quiet intro or outro gets a sparser chart, not an
                                               # empty one. (What emptied 20-37 s intros and whole outros on a third of 37 full-length songs was something
                                               # else: dynamics had been applied before deciding where a chart starts and ends. See timing_steps.)
DYNAMICS = 2.0                                 # how strongly step density follows the song's intensity (settings "dynamics"; 0 = off). On 54
                                               # held-out songs steps per 10 s follow the song's intensity at +0.69 without it, +0.70 at 1.0, +0.73
                                               # at 2.0 (human charts +0.77), with overlap, judge and how much charts vary from stretch to stretch
                                               # (std / mean 0.37-0.38; human 0.36) unchanged. Not tried beyond 2.0.


def level_of(steps_per_second, meta):
    """The level (1-19) whose typical density is closest to this one."""
    table = np.array([meta["level_nps"][str(lv)] for lv in range(1, 20)])
    return int(np.argmin(np.abs(np.log(table) - np.log(max(steps_per_second, 1e-3))))) + 1


FAST = 0.17                                    # seconds: steps closer together than this (6 a second) count as a fast run


def stamina(t):
    """(longest run of steps less than FAST apart, most steps in any 8 seconds) of a chart with step times t."""
    t = np.unique(np.round(np.asarray(t, float), 3)); best = cur = 0
    for f in np.diff(t) < FAST:
        cur = cur + 1 if f else 0; best = max(best, cur)
    return (best + 1 if best else 0), int((np.searchsorted(t, t + 8.0, "left") - np.arange(len(t))).max()) if len(t) else 0


def stamina_level(t, meta):
    """The lowest level whose human charts ask for this much stamina: settings "stamina" holds, per level, the longest fast
    run and the most steps in any 8 s that 95% of official charts of that level stay within. A chart labelled by its
    average density alone can hide a stream three levels above its number: in a library of 37 full-length songs, 44% of
    the bar model's level 11-13 charts were over those limits (typical longest run at level 12: 21 steps; human: 4)."""
    st = meta.get("stamina")
    if not st:
        return 1
    run, per8 = stamina(t); ok = (np.array(st["run"]) >= run) & (np.array(st["per8"]) >= per8)
    return int(np.argmax(ok)) + 1 if ok.any() else len(ok)


def feel_level(t, six, w):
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


def intensity(mel, st=None, carried=None):
    """How intense the song is at each 10 ms frame, in standard deviations from its own average (QUIET..2), two seconds
    at a time: how loud the whole mix is and - if the song has been separated (st = hear.stems) - how loud the vocal, the bass
    and the other instruments each are, averaged. The timing model follows the drums, and a drum loop is the same in a
    bare intro and a full chorus: on a 4-minute song the top level stayed between 3 and 5 steps a second throughout.
    Human charts put more steps where the mix is louder (a link of +0.3 across 770 charts, over and above what the timing
    model expects) and differ 20-40% more from section to section than the model's expectation does.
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


def vocal_led(st, probs, grid, spacing):
    """Stretches of a song that the vocal carries: the drums have dropped well below their usual level while the vocal is
    at its usual level (and is a voice at all: VOICE). st = hear.stems (per 10 ms frame and part: loudness in column 20, how fast it is getting louder in
    column 21 of each part's 22), probs = level -> the timing model's curve, spacing = level -> its coarsest note spacing
    in beats.
    The timing model learned from dance-game charts, which follow the drums: handed a bare vocal it is sure of almost
    nothing (0-5 moments per 5 s against 15 for the drums alone), so a rapper going hard over a dropped beat got a
    near-empty chart. Inside a carried stretch the vocal stands in for the drums, the way a charter would write it:
    every syllable is moved to the nearest grid line (within 40 ms of where this vocal usually sits relative to the
    lines - a laid-back delivery, and a voice's slower attack, put it a steady 0-50 ms behind them; off the grid
    neither the bar rhythms nor the easy levels could use it), lines with a strong syllable and lines on the beat come
    first, and each level gets 1.5 times as many per second as the model expects in an ordinary passage of this song
    (the sum of its curve there; the curve puts a quarter on each neighbour of a step, so the sum counts a step 1.5
    times - found after the fact; with this rate the stretch comes out about as dense as the rest of the song) - up
    to half as many again if the vocal is busier than usual. Easy levels keep the pulse going on the beat where no
    syllable falls.
    Returns None if nothing is carried, else a dict: probs (with those lines raised), strong (level -> [T] the lines
    raised to "sure"), carried ([T] inside such a stretch), heard ([T] a line with a vocal sound start), ring ([T]
    seconds the vocal note on this line rings on, 0 if under 0.6 s), lift ([T] the vocal's loudness rise on this line,
    in standard deviations)."""
    T = len(next(iter(probs.values()))); st = np.concatenate([st, np.repeat(st[-1:], max(T - len(st), 0), 0)])[:T].astype(np.float32)
    sm = lambda x, n: np.convolve(np.pad(x, n // 2, "edge"), np.ones(n) / n, "valid")[:len(x)]
    dl, vl, vr = st[:, 20], st[:, 86], st[:, 87]
    d, v = sm(dl, 2 * FPS), sm(vl, 2 * FPS)
    sung = (v > np.median(vl) - 0.2) & (v > VOICE)             # at its usual level, and a voice at all
    w = sm(np.clip((np.median(d) - d - 0.25) / 0.25, 0, 1) * sung, FPS) > 0.5       # drums 0.5 (13 dB) under their usual level
    edge = np.flatnonzero(np.diff(np.r_[False, w, False].astype(int)))
    for a, b in zip(edge[::2], edge[1::2]):                                 # a stretch under 4 s is a drum break, not a passage
        if b - a < 4 * FPS:
            w[a:b] = False
    if not w.any():
        return None
    zv = (vr - vr.mean()) / (vr.std() + 1e-6)
    top = lambda x, bar: np.r_[False, (x[1:-1] > bar) & (x[1:-1] >= x[:-2]) & (x[1:-1] > x[2:]), False]
    start = top(zv, 1.0); where = np.flatnonzero(start)
    usual = start[~w & sung].sum() / max((~w & sung).sum(), 1)
    boost = float(np.clip(start[w].sum() / w.sum() / max(usual, 1e-6), 1.0, 1.5))
    lv10 = sm(vl, 10); rings = np.zeros(T, np.float32)                      # how long does each vocal note ring on?
    for f, nxt in zip(where, np.r_[where[1:], T]):                          # ... until the next syllable, or until it has died away
        seg = lv10[f + 10:min(nxt, f + 4 * FPS)]
        if w[f] and len(seg):
            quiet = np.flatnonzero(seg < seg[0] - 0.5); rings[f] = (10 + (quiet[0] if len(quiet) else len(seg))) / FPS
    pos = np.arange(int(np.ceil(float(grid.beat_at(0.0)) * 4)), int(float(grid.beat_at((T - 6) / FPS)) * 4)) / 4       # every 16th line, in beats
    fr = np.round(grid.time_at(pos) * FPS).astype(int); keep = (fr >= 5) & w[np.clip(fr, 0, T - 1)]; pos, fr = pos[keep], fr[keep]
    if len(fr) < 8:                                                         # the grid does not reach the stretch
        return None
    line = np.median(np.diff(fr)[np.diff(fr) < 2 * np.median(np.diff(fr))]); late = where[w[where]][:, None] - fr[None, :]
    late = late[np.arange(len(late)), np.abs(late).argmin(1)]                                  # each syllable's distance from its nearest line, frames
    late = int(np.clip(np.round(np.angle(np.exp(2j * np.pi * late / line).mean()) * line / (2 * np.pi)), 0, 5)) if len(late) else 0
    at = np.clip(fr + late, 0, T - 5)
    around = np.stack([np.where(start[at + k], zv[at + k], 0) for k in range(-4, 5)])           # the strongest syllable within 40 ms of where the vocal sits
    voice = around.max(0); src = at + around.argmax(0) - 4
    score = np.clip(voice, 0, 4) + np.where(pos % 1 == 0, 1.5, np.where(pos % 0.5 == 0, 0.75, 0.0))
    heard, ring, lift = np.zeros(T, bool), np.zeros(T, np.float32), np.zeros(T, np.float32)
    heard[fr[voice > 0]] = True; lift[fr] = voice; ring[fr] = np.where((voice > 0) & (rings[src] >= 0.6), rings[src], 0)
    edge = np.flatnonzero(np.diff(np.r_[False, w, False].astype(int))); out, strong = {}, {}
    for lv, p in probs.items():
        s = top(p, 0.5); per5 = [p[a:a + 5 * FPS].sum() for a in range(0, T - 5 * FPS, 5 * FPS) if not w[a:a + 5 * FPS].any()]
        rate = boost * float(np.median([x for x in per5 if x >= 1] or [0])) / 5     # steps per second wanted inside
        ok = (pos % spacing[lv] == 0) & ((voice > 0) | (pos % 1 == 0)); q = p.copy(); strong[lv] = np.zeros(T, bool)
        for a, b in zip(edge[::2], edge[1::2]):
            n = int(round(rate * (b - a) / FPS)); gap = 0.45 * FPS / max(rate, 1e-6)
            taken = list(np.flatnonzero(s[a:b]) + a)                       # what the model is sure of by itself stays, and counts
            for i in sorted(np.flatnonzero(ok & (fr >= a) & (fr < b)), key=lambda i: -score[i]):
                if len(taken) >= 2 * n:
                    break
                if all(abs(fr[i] - g) >= gap for g in taken) and (len(taken) < n or voice[i] > 0):   # the "maybe" half: only lines with a syllable
                    hi = 0.85 if len(taken) < n else 0.3
                    q[fr[i] - 1:fr[i] + 2] = np.maximum(q[fr[i] - 1:fr[i] + 2], [0.7 * hi, hi, 0.7 * hi]); strong[lv][fr[i]] = len(taken) < n; taken.append(fr[i])
        out[lv] = q
    return dict(probs=out, strong=strong, carried=w, heard=heard, ring=ring, lift=lift)


def with_memory(net, bar, wanted, probs, grid, beats, downs, mel, events, lead, meta, style, honest, density, strong=None, arc=None):
    """Choose every level's steps one after another, each choice knowing the earlier ones (src/rhythm.py). Hardest level
    first; each easier level chooses among the steps of the level above it (in human chart sets 91-94% of an easier
    chart's steps reappear in the harder one) and starts where that one starts.
    probs: level -> the timing model's curve for that level. bar: difficulty -> the bias at which the chooser matches
    human charts best. The bias is then moved, per chart, until the chart has the density typical of its level - but
    (honest) never by adding steps where nothing audibly starts. lead: per frame, the part of the song being followed
    starts a sound here (--follow); such steps count double and all others half. strong: level -> per frame, a line the
    vocal carries (vocal_led): the chooser judges a step by the drums it hears and would leave these out, so they go in.
    arc: per frame, added to the chooser's score of a step there ("dynamics": the song's intensity; probs come without it).
    Where a chart starts and ends is decided without it, or a quiet intro or outro loses every step.
    Returns [(difficulty, level, positions in 48ths of a beat, smoothed curve)], hardest first."""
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
        at = np.clip(np.round(grid.time_at(tick / TICKS) * FPS).astype(int), 0, T - 1)       # judged where the step is written,
        heard = events[at]                                                                      # not where the model pointed
        shift = None if lead is None else np.log(2.0) * np.where(lead[at], 1.0, -1.0)
        if strong is not None:
            shift = (0 if shift is None else shift) + 6.0 * np.maximum.reduce([strong[level][np.clip(at + d, 0, T - 1)] for d in (-1, 0, 1)])
        calm = shift                                            # the scores without dynamics
        if arc is not None:
            shift = (0 if shift is None else shift) + arc[at]
        strict = ~heard if honest else np.zeros(len(idx), bool)   # these must clear the ordinary bar, whatever the dial says
        lo, hi, want = bar[slot] - 2.0, bar[slot] + 1.5, None    # how far the dial may move: never pad with steps it finds very unlikely
        for _ in range(2):                                      # two rounds of eight settings side by side (plus the ordinary one)
            biases = np.append(np.linspace(lo, hi, 8), bar[slot])
            chosen, score = rhythm.decode(net, X, off, bpos, idx, T, biases, strict=strict, bar=bar[slot], shift=shift); n = chosen[:8].sum(1)
            if want is None:                                    # the stretch the chooser itself considers chart-worthy, at the ordinary setting
                plain = chosen[8] if arc is None else rhythm.decode(net, X, off, bpos, idx, T, [bar[slot]], strict=strict, bar=bar[slot], shift=calm)[0][0]
                own = idx[plain] if plain.sum() >= 8 else idx
                want = meta["level_nps"][str(level)] * density * max((own[-1] - own[0]) / FPS, 10.0)
                strict = strict | (idx < own[0]) | (idx > own[-1])    # ... and a busier chart does not start earlier or end later than that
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


def bar_rhythms(meta, wanted, probs, grid, mel, events, style, honest, seed, title, pack, density=1.0, lead=None, alive=None, lift=None, sure=None, later=None):
    """Generator (nets.drive): rhythm one bar at a time (src/bars.py) instead of step by step. Easiest level first; every
    harder level is shown, bar by bar, the level written just before it (models trained with --link: they learned from
    human chart sets how a harder chart builds on an easier one). Older models are instead rewarded for each step of the
    level below that they keep (meta "bars_keep", per step; 0 = levels are written independently): by hand that either
    made hard charts run on in sixteenths or made them square. The song
    draws one style code - which of the ways human charts are put together it will be written in - and keeps it for all
    its levels (meta "style_code" fixes it). A bar has as many positions as the model was built for (16 = sixteenths
    only, 48 = also the triplet and swung positions between them); Beginner and Easy stay on quarter and eighth notes.
    The chart runs over the bars between the first and last moment the timing model is confident of a step at the
    hardest level. Returns [(difficulty, level, positions in 48ths of a beat, None)], hardest first, and the style code."""
    import zlib, bars
    stock = np.load(f"runs/{meta['bars']}/stock.npz"); vocab = stock["vocab"]
    P = int(stock["P"]) if "P" in stock else 16; U = 2 if P == 24 else 1    # positions per rhythm choice; choices per bar (a stock of 24 holds half bars)
    step = 192 // (P * U)                                           # 48ths of a beat from one position to the next
    linked = "extra" in stock and int(stock["extra"]) > 0; below = np.zeros((0, 0), np.float32)   # the model is shown the level below
    stam = meta.get("stamina")                                      # per level: longest fast run, most steps in 8 s (stamina_level)
    code = int(meta.get("style_code") or np.random.default_rng([seed, zlib.crc32(title.encode())]).choice(len(stock["share"]), p=stock["share"]) + 1)
    T = len(events); out, above = [], None
    sure = np.flatnonzero(probs[max(lv for _, lv in wanted)] >= 0.5) if sure is None else sure    # (given: decided before "dynamics" reshaped the curves)
    if len(sure) < 8:
        return out, code
    first, last = int(sure[0]) - 4, int(sure[-1]) + 4               # no level steps before or after these moments
    b0 = max(int(np.floor(float(grid.beat_at(sure[0] / FPS)) / 4)), 0); nb = max(int(np.floor(float(grid.beat_at(sure[-1] / FPS)) / 4)), b0) + 1 - b0
    u0, nu = U * b0, U * nb                                         # the same in rhythm choices
    tick = 192 * b0 + step * np.arange(nu * P)
    fr = np.clip(np.round(grid.time_at(tick / TICKS) * FPS).astype(int), 0, T - 1)
    bits = lambda m: (m.reshape(nu, P).astype(np.int64) << np.arange(P)).sum(1)       # one number per choice: bit k = position k
    z = bars.onset_z(mel, T)
    low = bars.level_below(mel, T) if "C" in stock and int(stock["C"]) == 4 else None   # a network trained with the mix's level as a fourth input
    told = bars.sound_twins(mel, grid.time_at(2.0 * (u0 + np.arange(nu + 1))), u0) if U == 2 and "pointer" in stock else None   # a network pointed at the half bar that sounds most alike
    if lift is not None:                                            # where the vocal carries the song, its sound starts count too (vocal_led)
        z = np.maximum(z, lift)
    heard = bars.near(z, fr) > 0.5                                  # something audibly starts at this position
    reach = meta.get("bars_reach")                                  # the filter below then counts a sound up to this share of a 16th note from the line (0.5: half way
    if reach:                                                       # to the next 16th line) instead of 20 ms: a stretch that sits off the tempo grid has its sounds between the lines
        w = max(int(round(reach * FPS * float(np.median(np.diff(grid.time_at(4.0 * (b0 + np.arange(nb + 1)))))) / 16)), 2)
        wide = lambda x: np.lib.stride_tricks.sliding_window_view(np.pad(np.asarray(x, np.float32), w, mode="edge"), 2 * w + 1).max(1)[fr]
        heard = wide(z) > 0.5
    led = None if lead is None else bars.near(lead.astype(np.float32), fr) > 0        # --follow: the followed part starts a sound here
    seconds = float(grid.time_at(4 * (b0 + nb)) - grid.time_at(4 * b0)) if alive is None else max(float(alive[-1]), 10.0)   # of music to step on
    own = stock["by_slot"].cumsum(1) >= meta["bars_own"] if meta.get("bars_own") and "by_slot" in stock else None   # [V, 5]: rhythms human charts of this difficulty or an easier one use
    temp = meta.get("bars_temp", 1.0)      # below 1 the model keeps closer to the rhythms it finds most likely. 0.9 looked best on the model alone
                                           # and was worse in the whole generator (83% of bars from a chart's 4 favourite rhythms; human 70%, at 1.0 77%)
    if stam:
        bar_sec = float(np.median(np.diff(grid.time_at(4.0 * (b0 + np.arange(nb + 1)))))); n8 = max(int(np.ceil(8.0 / bar_sec)), 1)
    for slot, level in sorted(wanted, key=lambda x: x[1]):
        if level not in probs:                                  # its timing was left for now (timing_steps, "late")
            probs[level] = yield from later(slot, level)
        ok = (fr >= first) & (fr <= last) & ((tick % int(GRID_STEP[slot] * TICKS) == 0) | (slot >= 2))   # inside the chart; this difficulty's note values
        if honest:                                              # only where something audibly starts, or the timing model is itself confident
            ok &= heard | ((wide(probs[level]) if reach else bars.near(probs[level], fr)) >= meta.get("bars_sure", 0.05)) | (False if led is None else led)
        chart = dict(feats=bars.position_feats(probs[level], z, fr, P, low), b0=u0, ctx=U * bars.CTX, slot=slot, meter=level, pack=pack, style=STYLES[style], code=code,
                     seed=[seed, zlib.crc32(title.encode()), level], own=None if own is None else own[:, slot], guide=meta.get("bars_guide", 1.0), keep_fair=meta.get("bars_keep_fair", False),
                     allowed=bits(ok), keep=None if linked else above, keep_weight=meta.get("bars_keep", 0.5), like=None if led is None else bits(led),
                     below=(below if len(below) else np.zeros((nu, P + 3), np.float32)) if linked else None,
                     budget=None if not stam else (int((FAST - 1e-4) / (bar_sec / (P * U))), stam["run"][level - 1], stam["per8"][level - 1] * n8 * bar_sec / 8.0, n8 * U))
        if told is not None:
            chart["twin"], chart["alike"] = told
        if "aim" in stock:                                      # a network told what to aim for (train_aim.py: the level's typical busiest 8 s,
            chart["below"] = np.concatenate([chart["below"], np.full((nu, 1), float(stock["aim"][level - 1]) + np.log(density), np.float32)], 1)   # or steps a second): no dial
        # The density dial: the model is asked for this level and for a few easier and harder ones (same draws), and the
        # version whose step count is closest to what is typical of the level is kept. (A flat bonus per step, tried
        # first, pushed every bar towards "busier" alike and erased the contrast between bars.) The allowed positions
        # cap how far it can go, so a sparse song still tops out lower.
        want = meta["level_nps"][str(level)] * density * seconds
        if meta.get("bars_dial", "level") in ("level", "feel") and "aim" not in stock:
            asks = sorted({int(np.clip(level + d, 1, 19)) for d in meta.get("bars_asks", (-2, -1, 0, 1, 2, 3, 5, 7))})
            pats = yield from bars.rhythm_steps([dict(chart, meter=m) for m in asks], vocab, temp)
        else:                                                   # "none": take the model's own idea of the level (one draft: half the time for a
            pats = yield from bars.rhythm_steps([chart], vocab, temp)   # song, 3-5% too few steps at the easy levels, overlap 0.709 against 0.714)
        count = [int(bars.pop(q).sum()) for q in pats]; near = np.argsort([abs(c - want) for c in count], kind="stable")      # the drafts, closest step count first
        if meta.get("bars_dial") == "feel" and len(pats) > 1 and slot >= meta.get("feel_from", 0):   # ... or closest in what the chart would feel like: on a full song with quiet
            felt = []                                           # stretches the count over the whole song says little about its hardest part
            for q in pats:
                tk = tick[((q[:, None] >> np.arange(P)) & 1).astype(bool).ravel()]
                felt.append(feel_level(grid.time_at(tk / TICKS), np.isin(tk % 48, (12, 36)), meta["feel"]) if len(tk) >= 8 else 0.0)
            near = np.argsort([abs(f - level) for f in felt], kind="stable")
        above = pats[int(near[0])]    # (keeping the level's own draft whenever it is within 10% or 20% of the count changed nothing: 11-16)
        if meta.get("bars_critic") and len(pats) > 1:           # of the few closest, the one a critic finds most human (src/critic.py)
            few = near[:meta.get("bars_critic_keep", 4)]
            above = pats[int(few[critic_pick(meta["bars_critic"], [pats[k] for k in few], chart["feats"], intensity(mel)[fr].reshape(nb, 48), b0, level, slot)])]
        below = bars.below_feats(above, u0, level, nu, u0, P) if linked else below
        ticks = tick[((above[:, None] >> np.arange(P)) & 1).astype(bool).ravel()]
        if len(ticks) >= 8:
            out.append((slot, level, ticks, None))
    return out, code


_BARS = {}
_ARROWS_CPU = {}                                                  # the arrow network on the CPU, for arrows.cached (fast_runner)
_CRITIC = {}


def critic_pick(name, drafts, feats, arc, b0, level, slot):
    """Which of several rhythm drafts of one chart a rhythm critic (src/critic.py, trained --rhythm) finds most human.
    drafts: rhythm numbers per choice (two half bars are joined into a bar); feats [choices, positions, 3]
    (bars.position_feats); arc [bars, 48]: the song's intensity at every position; b0: the first bar."""
    import critic
    from place3 import meter_index
    if name not in _CRITIC:
        _CRITIC[name] = critic.load_model(name, "cpu")
    model, ck = _CRITIC[name]; f4 = critic.feats4(np.ascontiguousarray(feats).reshape(-1, 48, 3), arc); pictures = []
    for d in drafts:
        d = np.asarray(d, np.int64); d = d if feats.shape[1] == 48 else d[0::2] | (d[1::2] << 24)
        g = np.zeros((len(d), 48, 4), np.uint8); g[..., 0] = (d[:, None] >> np.arange(48)) & 1; pictures.append((g, f4, b0, meter_index(level), slot))
    return int(np.argmax(critic.score(model, ck, pictures, "cpu")))


def fast_runner(meta, dev, placer, arrow):
    """nets.torch_runner, with the bar-rhythm model and the arrow model answered by bars.cached and arrows.cached on the CPU
    (the bar model: a third of the time for a song)."""
    run = torch_runner(dev, placer, arrow, beats=meta.get("beats", "final0"))
    import arrows
    if meta["arrows"] not in _ARROWS_CPU:
        _ARROWS_CPU[meta["arrows"]] = load_arrows(meta["arrows"], "cpu")
    fast = {"arrows": arrows.cached(_ARROWS_CPU[meta["arrows"]])}
    if meta.get("bars"):
        import bars
        fast["bars"] = bars.cached(bars_model(meta, "cpu"))
    return lambda name, x: fast[name](x) if name in fast else run(name, x)


def bars_model(meta, dev):
    """The bar-rhythm network named in the settings (kept loaded between songs), or None if the settings name none."""
    if not meta.get("bars"):
        return None
    if (meta["bars"], str(dev)) not in _BARS:
        import bars
        _BARS[(meta["bars"], str(dev))] = bars.load_model(meta["bars"], dev)[0]
    return _BARS[(meta["bars"], str(dev))]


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


def chart_steps(mel, wav22, title, artist, music, meta, style="ddr_ac", seed=0, density=1.0, levels=None, honest=True, lead=None, inst=None):
    """Generator (nets.drive): the whole generator after decoding, numpy only. mel = logmel of the song (32 kHz),
    wav22 = the same song mono at 22.05 kHz (for the beat tracker), music = the audio file name the .sm points to,
    meta = runs/meta.json, lead = per 10 ms frame: the part being followed starts a sound here (make's follow).
    Returns (.sm text, info: tempo, title, artist, per-chart summary, seconds, models). The browser runs the three stages
    separately: timing for every level first (that tells which levels the song carries), then arrows only for the level
    the player picks, the others when the song is downloaded."""
    song = yield from timing_steps(mel, wav22, title, artist, music, meta, style, seed, density, levels, honest, lead, inst)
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


def timing_steps(mel, wav22, title, artist, music, meta, style="ddr_ac", seed=0, density=1.0, levels=None, honest=True, lead=None, inst=None):
    """Generator (nets.drive): everything before the arrows - beats, tempo grid, the steps of every level asked for, and
    which levels the song really carries (honest). Returns the song for arrow_charts / sm_of: song["todo"] holds one chart
    per kept level, each with its "level" and named difficulty "slot".
    inst: the song separated into drums / bass / other / vocals (hear.stems: [frames, 88]); make does that when the
    settings ask for instrument-aware jumps and freezes or for following the vocal where it carries the song."""
    title, artist = clean(title), clean(artist)
    logits, beats, downs = yield from track_steps(wav22)
    grid, info = tempo_map(beats, downs, onset=onset_strength(mel), **({"double_below": meta["double_below"]} if "double_below" in meta else {}))
    bf = beat_features(logits, beats, mel.shape[0])
    if not meta.get("ddr_intro"):
        # The timing model is told how far each moment is from the song's start and end, and learned from DDR cuts to
        # leave the first seconds empty: on songs whose music starts at once, charts began 10-30 s late. Told "mid-song"
        # throughout, it starts when the music gives it something to step on. ("ddr_intro": the old behaviour, for the
        # comparison with human DDR charts.)
        bf[:, NBEAT:] = 1.0
    pack = PACK_INDEX.get(meta.get("pack"), 0)                    # the game release whose style is asked for
    events = audible(mel)
    if lead is not None:
        lead = np.concatenate([lead, np.zeros(max(len(events) - len(lead), 0), bool)])[: len(events)]
        events = events | lead
    wanted = [(int(meta["level_slots"][str(lv)]), int(lv)) for lv in (levels or meta["levels"])]     # (named difficulty 0-4, level number)
    # 1. timing: the timing model scores every moment for each level; the rhythm chooser turns that into steps
    net, chooser = rhythm.load(meta["rhythm"])
    probs, top = {}, max(wanted, key=lambda x: x[1])
    # With the bar model and no separated instruments, only the hardest level's timing is needed before the rhythm starts
    # (it says where the chart begins and ends); every other level's is asked for just before that level's rhythm
    # (bar_rhythms, "late"). Same requests and answers in another order: a browser runs the two networks side by side.
    late = bool(meta.get("bars")) and inst is None
    for slot, level in ([top] if late else wanted):
        probs[level] = yield from predict_steps(mel, bf, slot, STYLES[style], pack=pack, meter=level)
    # Seconds of music there is to step on, up to each frame: within 2 s of a moment the timing model is sure of a step at
    # the hardest level. A chart's steps per second - which is what its level says - is counted over that time, the same
    # for every level of the song: a song given whole can have a minute of spoken outro, and neither that nor a chart
    # stopping a few bars early may change which of two charts counts as the harder one.
    led = flags = None
    if inst is not None:
        import stems_study
        flags = stems_study.onset_flags(inst)                     # [frames, 4]: does that part start a sound here?
        led = vocal_led(inst, probs, grid, {lv: GRID_STEP[sl] for sl, lv in wanted}) if meta.get("vocal_led", True) else None
    if led is not None:                                           # stretches the vocal carries: its sound starts stand in for drum hits
        probs = led["probs"]
        events = events | np.maximum.reduce([np.roll(led["heard"], d) for d in (-2, -1, 0, 1, 2)])
        info["vocal_led_lines"] = int(led["heard"].sum())           # grid lines that took a syllable
    sure = np.flatnonzero(probs[max(lv for _, lv in wanted)] >= 0.5)
    live = np.convolve(probs[max(lv for _, lv in wanted)] >= 0.5, np.ones(4 * FPS + 1), "same") > 0
    alive = np.concatenate([[0.0], np.cumsum(live) / FPS])
    per_second = lambda t: len(t) / max(float(alive[-1]), 10.0)
    # Only now, with where the chart starts, ends and has music to step on settled by the timing model's own confidence:
    # dynamics. (Applied before, it lowered that confidence in quiet intros and outros, and charts began later and ended
    # earlier - on one song the last 94 s lost every step.)
    # The step-by-step chooser has its own setting, off by default: on the 62 held-out songs the judge went from 0.906 to
    # 0.917 at 0.5 and 0.927 at 1.0 with it (the bar model: 0.802 -> 0.804), overlap 0.770 -> 0.766 / 0.764.
    strength = meta.get("dynamics", DYNAMICS) if meta.get("bars") else meta.get("dynamics_steps", 0.0)
    arc = strength * intensity(mel, inst, None if led is None else led["carried"]) if strength else None
    if meta.get("bars"):                                          # rhythm one bar at a time, in one of the styles human charts come in
        push = (lambda p: p) if arc is None else (lambda p: (lambda q: 1 / (1 + np.exp(-(np.log(q / (1 - q)) + arc))))(np.clip(p.astype(np.float64), 1e-6, 1 - 1e-6)).astype(np.float32))
        moved = {lv: push(p) for lv, p in probs.items()}          # denser where the song is intense, sparser where it is mellow

        def later(slot, level):                                   # (generator) a level's timing, asked for when its rhythm is about to be written
            probs[level] = yield from predict_steps(mel, bf, slot, STYLES[style], pack=pack, meter=level)
            return push(probs[level])
        picked, info["style_code"] = yield from bar_rhythms(meta, wanted, moved, grid, mel, events, style, honest, seed, title, pack, density, lead, alive, None if led is None else led["lift"], sure,
                                                             later if late else None)
        picked.sort(key=lambda x: x[1])
    else:
        picked = sorted(with_memory(net, {int(k): v for k, v in chooser["bias"].items()}, wanted, probs, grid, beats, downs, mel, events, lead, meta, style, honest, density,
                                    None if led is None else led["strong"],     # (no extra push where the vocal carries: the chooser follows a
                                    arc if arc is None or led is None else np.where(led["carried"], np.minimum(arc, 0), arc)),   # vocal by itself at the upper levels, and with
                                                                                # its lines forced in as well, a level-14 chart reached 9 steps a second there)
                        key=lambda x: x[1])
    if not meta.get("ddr_intro"):                                 # ... but not before the player has had time to see the first arrow
        picked = [(sl, lv, tk[grid.time_at(tk / TICKS) >= READY], sm) for sl, lv, tk, sm in picked]
        picked = [x for x in picked if len(x[2]) >= 8]
    if honest:
        # label each chart by the level whose typical density it actually reaches - or, if its fast runs and busiest
        # stretches belong to a harder level, by that - (never above the level asked for); a chart that only repeats a
        # lower level's label is dropped
        kept, last = [], 0
        for slot, level, ticks, sm in picked:
            t = grid.time_at(ticks / TICKS)
            real = min(level, max(level_of(per_second(t), meta), stamina_level(t, meta)))     # the harder of its density and its stamina
            if meta.get("label") == "feel":                     # ... or the level it feels like (it may be above the level asked)
                felt = feel_level(t, np.isin(ticks % 48, (12, 36)), meta["feel"])      # ("feel_tol": this close to the level asked, the level asked
                real = level if abs(felt - level) <= meta.get("feel_tol", 0.0) else int(np.clip(round(felt), 1, 19))   # stands - the formula itself is typically half a level off)
            if real > last:
                kept.append((slot, real, ticks, sm)); last = real       # the difficulty name stays: it says which note values the chart uses
        picked = kept
    todo = []
    for slot, level, ticks, _ in picked:
        b = ticks / TICKS
        t = grid.time_at(b)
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
    at once. Arrows are sampled, and now and then a sample runs away into wall-to-wall jumps or holds (humans exceed 20%
    jumps in about 1 chart in 25, and 15% holds in about 1 in 12), or leaves out steps because both feet were held. Such
    charts are written again with jumps and holds made less likely."""
    todo, meta, seed, idx = song["todo"], song["meta"], song["seed"], list(which)
    share = lambda steps, f: sum(1 for _, st, _ in steps if f(st)) / max(len(steps), 1)
    asked = lambda c, k: (c.get("sty") or (0, 0))[k] / 10             # (a chart asked to be jumpy or freeze-heavy has not run away by being so)
    off = lambda c, steps: (share(steps, lambda st: sum(v > 0 for v in st) > 1) > max(0.2, asked(c, 0) + 0.08) or share(steps, lambda st: 2 in st) > max(0.15, asked(c, 1) + 0.06)
                            or len(steps) < 0.97 * len(c["t"]))
    echo = dict(mirror=meta.get("echo_mirror", 0.0), copy=meta.get("echo_copy", 0.0), down_jump=meta.get("down_jump", 0.0), shape=tuple(meta.get("echo_shape", (0.0, 0.0))),
                inst=tuple(meta.get("inst_bias", (0.0,) * 5)))   # bars that mirror / repeat a recent bar (arrows.echo_plan); jumps on bar starts
    echo["hold_temp"] = meta.get("hold_temp", 1.0)                # under 1: freeze lengths closer to the likeliest one (arrows.arrow_steps)
    echo["hold_fit"] = meta.get("hold_fit")                       # weights on freeze lengths that end on / run past the next step
    if meta.get("hold_model"):                                    # freeze lengths from their own small network (src/holdlen.py)
        echo["hold_model"] = dict(np.load(f"runs/{meta['hold_model']}.npz"))
    echo["temperature"] = meta.get("arrow_temp", 1.0)             # below 1: the arrow model keeps to its likeliest choices; above: bolder
    easy = meta.get("hold_fit_easy")                              # levels 1-5: after a freeze human charts leave about a beat of air (a step follows
    ch = lambda i: dict(todo[i], hold_fit=tuple(easy)) if easy and todo[i]["level"] <= 5 else todo[i]     # within 0.15 s of its end 4% of the time; 50-77% above)
    out = yield from arrow_steps([ch(i) for i in idx], jump_bias=meta.get("jump_bias", 0.0), jack_bias=meta.get("jack_bias", 0.0), **echo)
    for attempt in (1, 2, 3):
        redo = [k for k, st in enumerate(out) if off(todo[idx[k]], st)]
        if not redo:
            break
        again = yield from arrow_steps([dict(ch(idx[k]), seed=[*np.atleast_1d(todo[idx[k]].get("seed", seed)).tolist(), attempt]) for k in redo],
                                       jump_bias=meta.get("jump_bias", 0.0) - 0.3 * attempt, hold_bias=-0.6 * attempt, jack_bias=meta.get("jack_bias", 0.0), **echo)
        for k, st in zip(redo, again):
            out[k] = st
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
    charts, summary = [], []
    for i in sorted(written):
        c, steps = todo[i], written[i]
        meter = c["level"]
        is_named = named[c["slot"]] == meter
        charts.append((SLOT_NAMES[c["slot"]] if is_named else "Edit", meter, chart_rows(steps), "" if is_named else f"Level {meter}"))
        shift, sharp, _ = sync_check(mel, c["t"])               # independent check: do the written steps sit on the audio's onsets?
        summary.append({"difficulty": SLOT_NAMES[c["slot"]], "level": meter, "steps": len(steps), "steps_per_second": round(float(c["nps"]), 2),
                        "on_sound": round(c["on_sound"], 2),           # share of its steps where something audibly starts
                        "sync_shift_ms": 10 * shift, "sync_sharpness": round(sharp, 1),
                        "jumps": sum(1 for _, st, _ in steps if sum(v > 0 for v in st) > 1), "holds": sum(1 for _, st, _ in steps if 2 in st)})
    info = dict(song["info"], title=song["title"], artist=song["artist"], charts=summary, seconds=round(mel.shape[0] / FPS, 1),
                models=[meta["placer"], meta.get("bars") or meta["rhythm"], meta["arrows"]])
    return sm_text(song["title"], song["artist"], song["music"], grid, charts, preview_start=max(song["sample"], 0)), info


def make(path, title=None, artist=None, out="songs", style="ddr_ac", seed=0, meta=None, models=None, dev=None, density=1.0, levels=None,
         honest=True, follow=None, crop=0.0, style_code=None, rhythm=None, stems=None):
    """crop: 0 (default) = chart the song exactly as given. A number: a song more than half a minute longer than this many
            seconds is first cut down to about this length the way DDR cuts are made - the opening, then the ending,
            joined on a bar line (src/cuts.py). Off by default because the joins do not sound good enough; a better way
            to shorten a song to about two minutes is still to do.
    stems: the song separated into drums / bass / other / vocals (hear.stems), if already known (the tests read it from
            disk); otherwise it is separated here. Used for instrument-aware jumps and freezes, for "follow", and for
            following the vocal through stretches where the drums drop out (vocal_led; settings "vocal_led": false = off).
    rhythm: "steps" = choose the rhythm step by step (src/rhythm.py: closer to what most charters would write, steadier)
            instead of one bar at a time in a drawn style (src/bars.py: more varied). The title gets "(step by step)"
            appended, so both versions of a song can sit side by side.
    style_code: 1-8 = write the song in that charting style (src/bars.py; README, Results 12); None = the song draws one,
            the same every time for the same title and seed.
    levels: which level numbers to write a chart for (default in runs/meta.json: every level 1-19).
    density: 1.2 asks for about 20% more steps than is typical of each level.
    honest: a step the chooser is not confident about is only added where something audibly starts, and each chart is
            labelled with the level its density actually reaches (a sparse song tops out lower; duplicates are dropped).
            Turn off to get exactly the levels asked for (used by the whole-pipeline test).
    follow: "vocals", "drums", "bass" or "other" = separate the song into those four parts first (Demucs; seconds on the
            GPU, a minute or two without) and prefer steps where that part starts a sound. A matter of taste, not accuracy:
            human charts follow the drums (src/stems_study.py). The title gets the part's name appended."""
    import torch
    path = pathlib.Path(path)
    meta = meta or json.load(open("runs/meta.json"))
    if style_code:
        meta = dict(meta, style_code=int(style_code))
    if rhythm == "steps":
        meta = {k: v for k, v in meta.items() if k != "bars"}
    dev = dev or torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    placer, arrow = models or (load_placer(meta["placer"], dev)[0], load_arrows(meta["arrows"], dev))
    tag_title, tag_artist = tags(path)
    title, artist = clean(title or tag_title), clean(artist or tag_artist)
    pieces = None                                                 # which stretches of the original the cut is made of
    if crop and cuts.seconds(path) > crop + 30:
        import soundfile, tempfile
        sound, pieces = cuts.crop(path, crop, str(dev))
        path = pathlib.Path(tempfile.mkdtemp()) / "cut.wav"       # from here on the cut is the song
        soundfile.write(str(path), sound, 44100)
    mel = logmel(decode(path))
    lead = None                                                   # per frame: does the part being followed start a sound here?
    need = follow or any(meta.get("inst_bias", ())) or meta.get("vocal_led", True)
    if stems is None and need:                                    # separate the song into drums, bass, other, vocals (Demucs)
        import hashlib, hear
        st_ = path.stat(); kept = pathlib.Path("data/hear/own") / (hashlib.sha1(f"{path.resolve()}|{st_.st_size}|{st_.st_mtime_ns}".encode()).hexdigest()[:16] + ".npy")
        if kept.exists():                                         # separating takes longer than everything else together: keep it per file
            stems = np.load(kept)
        else:
            stems = hear.stems({"audio": str(path)}, str(dev)).astype(np.float16); kept.parent.mkdir(parents=True, exist_ok=True); np.save(kept, stems)
    if follow:
        import stems_study
        lead = stems_study.onset_flags(stems)[:, stems_study.STEMS.index(follow)]
        title = f"{title} ({follow})"
    if rhythm == "steps":
        title = f"{title} (step by step)"
    safe = re.sub(r"[^\w .,'()&!+-]", "_", title).strip() or "song"
    music = safe + ".ogg"
    text, info = drive(chart_steps(mel, decode(path, 22050), title, artist, music, meta, style, seed, density, levels, honest, lead,
                                   stems if need else None),
                       fast_runner(meta, dev, placer, arrow))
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
    if len(sys.argv) == 1:                                        # no arguments: self-check of the selection helper
        conf = np.array([.9, .8, .7, .6, .5, .4]); heard = np.array([1, 0, 0, 1, 1, 1], bool)
        assert sorted(pick(conf, heard, 4, 0.25)) == [0, 1, 3, 4] and sorted(pick(conf, heard, 4, 0.0)) == [0, 3, 4, 5] and len(pick(conf, heard, 9, 1.0)) == 6
        from chart import Grid
        T = 60 * FPS; st = np.zeros((T, 88), np.float32); st[:, 20] = 2.0; st[20 * FPS:40 * FPS, 20] = 0.8; st[:, 86] = 2.4      # drums drop out from 20 to 40 s
        st[3::25, 87] = 5.0; st[30 * FPS + 3, 87] = 0; st[30 * FPS + 28, 87] = 0   # the vocal starts a sound every 8th note at 120 BPM, 30 ms late, and holds one note for 0.75 s
        p = np.zeros(T, np.float32); p[::50] = 0.9                               # the timing model: sure on every beat ...
        p[20 * FPS:40 * FPS] = 0                                                 # ... but deaf while the drums are out
        p[1::50] = p[49::50] = 0.05                                               # (its curve sums to 1 per beat)
        q, heard, ring, lift = (lambda r: (r["probs"], r["heard"], r["ring"], r["lift"]))(vocal_led(st, {9: p, 2: p}, Grid([0.0, 120.0], [0.0, 60.0]), {9: 0.25, 2: 1.0})); sure = lambda x, a, b: np.flatnonzero(x[a * FPS:b * FPS] >= 0.8)
        assert len(sure(p, 22, 38)) == 0 and (sure(q[9], 22, 38) % 50 == 0).all() and len(sure(q[9], 22, 38)) >= 31, sure(q[9], 22, 38)   # the beat is back, on the grid (bar the one beat with no syllable)
        assert (sure(q[2], 22, 38) % 50 == 0).all() and len(sure(q[2], 22, 38)) >= 31 and (q[9][:19 * FPS] == p[:19 * FPS]).all() and heard[25 * FPS] and not heard[10 * FPS] and not heard[25 * FPS + 3]
        assert abs(ring[30 * FPS - 25] - 0.75) < 0.02 and ring[25 * FPS] == 0 and lift[25 * FPS] > 1
        assert vocal_led(np.tile(st[:1], (T, 1)), {9: p}, Grid([0.0, 120.0], [0.0, 60.0]), {9: 0.25}) is None    # drums never drop: nothing changes
        m = {"stamina": {"run": [2, 2, 4, 8], "per8": [8, 16, 24, 32]}}; stream = np.r_[np.arange(0, 20, 1.0), 20 + 0.1 * np.arange(6)]     # one step a second, then six fast ones
        assert feel_level(np.arange(0, 60, 0.125), np.zeros(480, bool), [1, 1, 1, 1, 0, 0, 0, 0, 0]) > feel_level(np.arange(0, 60, 0.5), np.zeros(120, bool), [1, 1, 1, 1, 0, 0, 0, 0, 0])
        assert stamina(stream) == (6, 13) and stamina_level(stream, m) == 4 and stamina_level(np.arange(0, 20, 1.0), m) == 1 and stamina_level(stream, {}) == 1
        mel = np.zeros((T, 80), np.float32); mel[30 * FPS:] = 3.0; arc = intensity(mel)                             # a song that gets louder half-way
        assert arc[:25 * FPS].max() <= QUIET + 0.1 and arc[:25 * FPS].min() >= QUIET and arc[35 * FPS:].min() > 0.9 and intensity(mel, st).shape == (T,)
        print("generate.py self-check passed; usage: python src/generate.py path/to/song.mp3"); sys.exit(0)
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--title"); ap.add_argument("--artist")
    ap.add_argument("--out", default="songs"); ap.add_argument("--style", default="ddr_ac", choices=list(STYLES))
    ap.add_argument("--seed", type=int, default=0, help="different seeds give different arrow patterns on the same steps")
    ap.add_argument("--density", type=float, default=1.0, help="1.2 asks for about 20%% more steps than is typical of each level")
    ap.add_argument("--levels", help="which levels to write, e.g. 3,6,9,12 (default: every level 1-19)")
    ap.add_argument("--crop", type=float, default=0.0, help="cut long songs down to about this many seconds, DDR style (default 0 = chart the song as it is)")
    ap.add_argument("--rhythm", choices=["bars", "steps"], help="bars (default): one bar at a time, in a drawn style, more varied; steps: step by step, steadier")
    ap.add_argument("--style-code", type=int, choices=range(1, 9), help="charting style 1-8 (default: drawn per song): 1 changeable, 2 steady and sparse, "
                    "3 lots of rests, 4 steady and busy, 5 sixteenth-heavy, 6 many rhythms and off-beats, 7 middle of the road, 8 rare outliers")
    ap.add_argument("--style-strength", type=float, help="how strongly the charting style counts (default 1.5; 1 = as the model learned it, 2-3 = styles further apart)")
    ap.add_argument("--follow", choices=["vocals", "drums", "bass", "other"], help="prefer steps where this part of the song starts a sound")
    a = ap.parse_args()
    lv = [int(x) for x in a.levels.split(",")] if a.levels else None
    meta = dict(json.load(open("runs/meta.json")), bars_guide=a.style_strength) if a.style_strength else None
    print(json.dumps(make(a.audio, a.title, a.artist, a.out, a.style, a.seed, meta=meta, density=a.density, levels=lv, follow=a.follow, crop=a.crop, style_code=a.style_code, rhythm=a.rhythm), indent=1))
