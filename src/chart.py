"""From tracked beats and predicted step times to a StepMania .sm file.

  tempo_map  - turn the beat tracker's beat times into a tempo (one BPM if the song is steady, a BPM per bar if not),
               the time of beat 0, and which beats start a bar
  quantize   - move each predicted step time onto the beat grid (16th notes, or triplets where they clearly fit better)
  sm_text    - write the chart file

Self-check:  python src/chart.py
"""
import math
import numpy as np

TICKS = 48                       # StepMania's finest grid: 48 positions per beat
GRID_SHIFT = -0.0106             # seconds; the beat tracker marks beats ~11 ms later than step charts do (python src/meta.py grid)
DOUBLE_BELOW = 80.0              # BPM; below this, chart at double tempo. Measured on training songs: for DDR-style packs
                                 # 80 and 100 agree with human charts equally often (92.5% vs 93.1%), but pop charters
                                 # keep slow songs slow, and 100 costs pop 5 points of agreement (81.9% vs 77.1%)
SLOT_NAMES = ["Beginner", "Easy", "Medium", "Hard", "Challenge", "Edit"]


class Grid:
    """Maps seconds <-> beat numbers. anchors: (beat number, time) pairs, tempo is constant between neighbours."""

    def __init__(self, anchor_beats, anchor_times):
        self.b, self.t = np.asarray(anchor_beats, float), np.asarray(anchor_times, float)

    def beat_at(self, t):
        t = np.asarray(t, float)
        out = np.interp(t, self.t, self.b)
        lo, hi = (self.b[1] - self.b[0]) / (self.t[1] - self.t[0]), (self.b[-1] - self.b[-2]) / (self.t[-1] - self.t[-2])
        out = np.where(t < self.t[0], self.b[0] + (t - self.t[0]) * lo, out)
        return np.where(t > self.t[-1], self.b[-1] + (t - self.t[-1]) * hi, out)

    def time_at(self, b):
        b = np.asarray(b, float)
        out = np.interp(b, self.b, self.t)
        lo, hi = (self.t[1] - self.t[0]) / (self.b[1] - self.b[0]), (self.t[-1] - self.t[-2]) / (self.b[-1] - self.b[-2])
        out = np.where(b < self.b[0], self.t[0] + (b - self.b[0]) * lo, out)
        return np.where(b > self.b[-1], self.t[-1] + (b - self.b[-1]) * hi, out)

    @property
    def bpms(self):
        """[(beat, bpm)] the way StepMania wants it; beat 0 must come first."""
        seg = 60 * np.diff(self.b) / np.diff(self.t)
        out = [(0.0, float(seg[0]))]
        for b, v in zip(self.b[1:-1], seg[1:]):
            if b > 0 and abs(v - out[-1][1]) > 1e-6:
                out.append((float(b), float(v)))
        return out

    @property
    def offset(self):
        """StepMania #OFFSET: minus the time (seconds into the audio) at which beat 0 happens."""
        return -float(self.time_at(0.0))


def onset_strength(mel):
    """How much louder each 10 ms frame got than the one before, summed over frequency bands (spectral flux)."""
    m = np.asarray(mel, dtype=np.float32)
    return np.concatenate([[0], np.maximum(m[1:] - m[:-1], 0).sum(1)])


def sync_check(mel, times, maxlag=15, fps=100):
    """Slide a chart's step times against the audio's onset curve. Returns (the shift, in 10 ms frames, at which steps sit
    on onsets best; how sharply that shift stands out, as a z-score; the mean onset strength there). A well-synced chart
    gives shift 0 and a z-score well above 2.5."""
    f = onset_strength(mel); f = (f - f.mean()) / (f.std() + 1e-6)
    idx = np.round(np.asarray(times) * fps).astype(int)
    scores = []
    for lag in range(-maxlag, maxlag + 1):
        j = idx + lag
        j = j[(j >= 0) & (j < len(f))]
        scores.append(f[j].mean() if len(j) else 0.0)
    scores = np.array(scores)
    best = int(scores.argmax())
    return best - maxlag, float((scores[best] - np.median(scores)) / (scores.std() + 1e-6)), float(scores[best])


def comb_score(onset, t0, period, fps=100):
    """Mean onset strength on the quarter- and 8th-note lines of a grid that has a beat at t0 (8ths count 0.6)."""
    k = np.arange(0, int((len(onset) / fps - t0 - 1) / (period / 2)))
    x = (t0 + k * period / 2) * fps
    x = x[(x >= 1) & (x < len(onset) - 2)]
    i = np.floor(x).astype(int); a = x - i
    v = onset[i] * (1 - a) + onset[i + 1] * a
    return float((v * np.where(np.arange(len(v)) % 2 == 0, 1.0, 0.6)).mean()) if len(v) else 0.0


def refine(onset, t0, period, reach=0.04):
    """Slide a steady grid (up to +-40 ms) to where the audio's onsets sit on its lines best, and allow the tempo to move
    by up to 0.15% if that fits clearly better (>1%). The beat tracker reports beats in 20 ms steps; this recovers the rest."""
    shifts = np.arange(-reach, reach + 1e-9, 0.002)
    mid = len(onset) / 200                                     # tempo changes pivot around the middle of the song
    best = max((comb_score(onset, t0 + d, period), t0 + d, period) for d in shifts)
    for pp in period * (1 + np.linspace(-0.0015, 0.0015, 13)):
        cand = max((comb_score(onset, t0 + d + (mid - t0) * (1 - pp / period), pp), t0 + d + (mid - t0) * (1 - pp / period), pp) for d in shifts)
        if cand[0] > best[0] * 1.01:
            best = cand
    return best[1], best[2]


def comb_fit(beats, period):
    """How well do the beat times sit on an evenly spaced grid with this period? Returns (agreement 0..1, time of a
    grid line). Works on the beat times as points on a circle, so missing beats, extra beats, or a stretch where the
    tracker slipped to the off-beat only lower the agreement a little instead of derailing the fit."""
    z = np.exp(2j * np.pi * beats / period).mean()
    return abs(z), (np.angle(z) / (2 * np.pi) * period) % period


def steady_from_audio(z, beats):
    """A steady grid found from the audio itself, for a song whose tracked beats fit no single grid. (The tracker slipping
    to the off-beat or to half speed for a stretch looks just like a wandering tempo.) The tempo is first the typical one
    of the song's 24-second sections, then tuned - together with where the beat falls - to where the song's onsets sit on
    the grid's quarter- and 8th-note lines best; a round BPM is preferred if it fits as well. z: onset curve in standard
    deviations. Returns (time of a beat, seconds per beat), or None for a song too short to say."""
    med = float(np.median(np.diff(beats))); per = []
    for a in np.arange(beats[0], beats[-1] - 12, 12.0):
        b = beats[(beats >= a) & (beats < a + 24)]
        if len(b) >= 12:
            c = med * np.linspace(0.94, 1.06, 1201); per.append(c[int(np.argmax([comb_fit(b, q)[0] for q in c]))])
    if len(per) < 3:
        return None
    def phase(pp, dt):
        ph = np.arange(0, pp, dt); sc = [comb_score(z, t, pp) for t in ph]; k = int(np.argmax(sc)); return sc[k], float(ph[k]), float(pp)
    best = phase(float(np.median(per)), 0.008)
    for span, n, dt in ((0.01, 201, 0.008), (0.0002, 41, 0.002)):          # coarse, then fine: the tempo to 1 part in 100,000
        best = max([best] + [phase(pp, dt) for pp in best[2] * (1 + np.linspace(-span, span, n))])
    for round_to in (1.0, 0.5):
        cand = round(60 / best[2] / round_to) * round_to
        if abs(cand - 60 / best[2]) < 0.05 and phase(60 / cand, 0.002)[0] >= 0.98 * best[0]:
            best = phase(60 / cand, 0.002); break
    return best[1], best[2]


def lateness(z, t0, period, span=16):
    """Every `span` beats of a steady grid (a beat at t0): [first beat's time, how many seconds the song's clear sound
    starts sit after the grid's 8th-note lines, how sharply they agree (0..1), how many there are], and the starts
    themselves (times, weights, angles on the 8th-note circle). z: onset curve in standard deviations."""
    pk = np.flatnonzero((z[1:-1] > 1.0) & (z[1:-1] >= z[:-2]) & (z[1:-1] > z[2:])) + 1
    t, w = pk / 100 + 0.005, z[pk].astype(float); ang = 2 * np.pi * (t - t0) / (period / 2); rows = []
    for a in np.arange(t0 + period * np.ceil(-t0 / period), len(z) / 100, span * period):
        m = (t >= a) & (t < a + span * period); c = (np.exp(1j * ang[m]) * w[m]).sum() / max(w[m].sum(), 1e-9)
        rows.append((a, np.angle(c) / (2 * np.pi) * period / 2, abs(c), int(m.sum())))
    return np.array(rows).reshape(-1, 4), t, w, ang


def jump(z, t0, period, least=0.025, clear=0.5, sides=4, edge=0.6):
    """A steady song whose beat jumps once and stays jumped - an edit, a sample dropped in between two sections: one song
    sat 45 ms late for its last 90 s, half the width of a "perfect" hit, and every step there came early. Looks at
    lateness() per 16 beats: if the clear stretches before some point and after it each agree among themselves and
    differ by `least` seconds or more (and by three times their own scatter), returns (time of the jump, how late the
    starts sit before it, how late after it; seconds, + is late); else None. The time is where the starts stop fitting
    the old place and begin to fit the new.
    Both sides must sit within `edge` of the way from an 8th-note line to the 16th beside it: starts near the 16th may
    be a rhythm on the 16ths and not a late clock, and moving such a side puts every beat on an off-16th.
    On the 5,096 stored songs (research/scratch/jump_edge.py; measure: the human chart's steps within 20 ms of our
    lines, easiest chart on 8th-note lines) it fires on 20 at 0.6: 0.65 -> 0.85, 16 better, 3 a little worse (all
    jumps of about 30 ms). With no limit it fires on 48, 41 better, but two songs lose every beat; the first of those
    comes in at 0.7. Before 11-16 noon the part after the jump was moved by the whole difference whichever side the
    grid fitted: 48 songs, the fit of the busiest chart WORSE on average (0.70 -> 0.67), ten of them ruined.
    ponytail: one jump a song (the largest), and none that lands a side near the 16th; split each side again if songs
    with two turn up."""
    rows, t, w, ang = lateness(z, t0, period); ok = (rows[:, 2] >= clear) & (rows[:, 3] >= 8); best = None
    for s in range(1, len(rows)):
        a, b = rows[:s][ok[:s], 1], rows[s:][ok[s:], 1]
        if len(a) >= sides and len(b) >= sides:
            d = np.median(b) - np.median(a); scatter = max(np.median(np.abs(a - np.median(a))), np.median(np.abs(b - np.median(b)))) + 0.005
            if abs(d) >= least and abs(d) >= 3 * scatter and max(abs(np.median(a)), abs(np.median(b))) <= edge * period / 4 and (best is None or abs(d) / scatter > best[0]):
                best = (abs(d) / scatter, np.median(a), np.median(b))
    if best is None:
        return None
    fa, fb = (w * np.cos(ang - 2 * np.pi * m / (period / 2)) for m in best[1:])      # how well each start fits the old place, the new
    j = int(np.argmax(np.concatenate([[0], np.cumsum(fa)]) + np.concatenate([np.cumsum(fb[::-1])[::-1], [0]])))
    return float(t[min(j, len(t) - 1)]), float(best[1]), float(best[2])


def jumped(grid, z, t0, period, info):
    """The steady grid, with one stretched (or squeezed) beat where the song's beat jumps (jump()), if it does; each
    side then sits on its own sound starts (the grid as given is a compromise between the two, or fits one of them)."""
    j = jump(z, t0, period)
    if j is None:
        return grid, info
    k = float(np.floor(grid.beat_at(j[0]))) - 1; b0, b1 = grid.b[0], grid.b[-1]
    if not b0 < k < b1 - 1:
        return grid, info
    ta, tb = grid.t[0], grid.t[-1]
    return (Grid([b0, k, k + 1, b1], [ta + j[1], float(grid.time_at(k)) + j[1], float(grid.time_at(k + 1)) + j[2], tb + j[2]]),
            dict(info, jump={"beat": k, "seconds": round(float(grid.time_at(k)), 2), "ms": round(1000 * (j[2] - j[1])), "before_ms": round(1000 * j[1])}))


def on_sixteenths(z, grid):
    """Share of the song's clear sound starts that lie within 15 ms of one of the grid's 16th-note lines."""
    pk = np.flatnonzero((z[1:-1] > 1.0) & (z[1:-1] >= z[:-2]) & (z[1:-1] > z[2:])) / 100 + 0.01
    return float(np.mean(np.abs(grid.time_at(np.round(grid.beat_at(pk) * 4) / 4) - pk) < 0.015)) if len(pk) else 0.0


def tempo_map(beats, downbeats, steady_share=0.6, tol=0.035, shift=GRID_SHIFT, double_below=DOUBLE_BELOW, onset=None, margin=0.0):
    """beats, downbeats: times in seconds from the beat tracker. Returns (Grid, info dict).
    shift: constant (seconds) added to the grid, to line the tracker's idea of 'the beat' up with step charts.
    double_below: if the tracked tempo is slower than this many BPM, chart at twice the tempo (step charts rarely go that slow).
    onset: onset_strength(mel) of the song; if given, a steady grid is fine-positioned on the audio (see refine)."""
    beats = np.asarray(beats, float) + shift
    downbeats = np.asarray(downbeats, float) + shift
    if len(beats) < 8:                                         # the tracker found no beat to speak of: plain 120 BPM grid
        return Grid([0.0, 8.0], [0.0, 4.0]), {"steady": True, "bpm": 120.0, "on_grid_share": 0.0, "bar_phase": 0, "no_beats_found": True}
    d = np.diff(beats)
    med = float(np.median(d))
    normal = d[np.abs(d - med) < 0.1 * med]
    coarse = float(normal.mean()) if len(normal) else med      # average of the normal-looking gaps: finer than one frame
    # steady tempo? scan periods near the coarse one for the grid the beats agree with best
    cands = coarse * np.linspace(0.97, 1.03, 1201)
    score = np.array([comb_fit(beats, p)[0] for p in cands])
    best = int(score.argmax())
    period = float(cands[best])
    for round_to in (1.0, 0.5):                               # prefer a round BPM when the beats agree with it just as well
        cand = round(60 / period / round_to) * round_to       # (switched off on 542 validation songs: 2 worse, 3 better -
        if abs(cand - 60 / period) < 0.25 and comb_fit(beats, 60 / cand)[0] >= score[best] - 0.01:     # kept at Skye's
            period = 60 / cand                                # word, 11-19: the BPM shown reads 128, not 127.97)
            break
    # (Centring the grid on its beats before the slide onto the audio, and running the grid 12 beats past the last one,
    # went 11-19: switched off on 542 validation songs they changed no grid, or harmed no more songs than they helped -
    # NOTEBOOK "Tempo-grid rule tests".)
    doubled = 60 / period < double_below
    if doubled:
        period /= 2
    agree, t_line = comb_fit(beats, period)
    k = np.round((beats - t_line) / period)                    # beat number of every tracked beat on that grid
    on_grid = np.abs(beats - (t_line + k * period)) < tol
    if on_grid.mean() >= steady_share:
        k0 = k.min()
        if onset is not None:
            o = np.asarray(onset, dtype=np.float32)
            anchor = t_line + k0 * period                      # first tracked beat, on the grid
            new_anchor, period = refine(o / (o.std() + 1e-6), anchor, period)
            t_line = new_anchor - k0 * period
        if len(downbeats):                                     # bars start where most of the tracker's bar marks fall
            phase = int(np.bincount((np.round((downbeats - t_line) / period) - k0).astype(int) % 4, minlength=4).argmax())
        else:
            phase = 0
        t0 = t_line + (k0 - (4 - phase) % 4) * period           # time of chart beat 0 (a bar start at or before the first beat)
        last = float(k.max() - k0)
        g, info = Grid([0.0, last], [t0, t0 + last * period]), {"steady": True, "bpm": round(60 / period, 3), "on_grid_share": float(on_grid.mean()), "bar_phase": phase, "doubled": doubled}
        return (g, info) if onset is None else jumped(g, (o - o.mean()) / (o.std() + 1e-6), t0, period, info)
    # unsteady tempo: number the beats as tracked and pin the grid to the tracked beat at every bar start
    k = np.concatenate([[0], np.cumsum(np.maximum(np.round(d / coarse), 1))])
    doubled = 60 / coarse < double_below
    if doubled:
        k, coarse = 2 * k, coarse / 2
    if len(downbeats):
        near = k[np.abs(beats[None, :] - downbeats[:, None]).argmin(1)].astype(int)
        phase = int(np.bincount(near % 4, minlength=4).argmax())
    else:
        phase = 0
    k = k + (4 - phase) % 4
    sm = np.convolve(np.pad(beats, 1, "edge"), [0.25, 0.5, 0.25], "valid")
    sm[0], sm[-1] = beats[0], beats[-1]
    sel = np.flatnonzero((k % 4 == 0) | (np.arange(len(k)) == len(k) - 1))
    ab, at = k[sel], sm[sel]
    if ab[0] > 0:                                              # extend back to beat 0 at the first bar's tempo
        at = np.concatenate([[at[0] - ab[0] * (at[1] - at[0]) / (ab[1] - ab[0])], at]); ab = np.concatenate([[0.0], ab])
    g = Grid(ab, at)
    if onset is not None:
        # Second opinion from the audio: if the song's own sounds sit on a steady grid at least as well as on the grid
        # pinned to the tracked beats, the tempo did not wander - the tracker did.
        o = np.asarray(onset, dtype=np.float32); z = (o - o.mean()) / (o.std() + 1e-6)
        cand = steady_from_audio(z, beats)
        if cand:
            t_line, period = cand
            d_audio = 60 / period < double_below
            if d_audio:
                period /= 2
            if on_sixteenths(z, Grid([0.0, 4.0], [t_line, t_line + 4 * period])) >= on_sixteenths(z, g) + margin:
                kk = np.round((beats - t_line) / period); k0 = kk.min()
                ph = int(np.bincount((np.round((downbeats - t_line) / period) - k0).astype(int) % 4, minlength=4).argmax()) if len(downbeats) else 0
                t0 = t_line + (k0 - (4 - ph) % 4) * period; last = float(kk.max() - k0)
                return jumped(Grid([0.0, last], [t0, t0 + last * period]), z, t0, period,
                              {"steady": True, "bpm": round(60 / period, 3), "on_grid_share": float(on_grid.mean()), "bar_phase": ph, "steady_from": "audio", "doubled": d_audio})
    return g, {"steady": False, "bpm": round(60 / coarse, 3), "on_grid_share": float(on_grid.mean()), "bar_phase": phase, "tempo_changes": len(g.bpms) - 1, "doubled": doubled}


def rhythm_class(beat_pos):
    """0 = on the beat (quarter note), 1 = half-way between beats (8th), 2 = anything finer (16ths, triplets)."""
    q = np.round(np.asarray(beat_pos, float) * 4).astype(int) % 4
    return np.where(q == 0, 0, np.where(q == 2, 1, 2))


# note values a step may be written as, in 48ths of a beat, coarsest first: 16th, triplet 12th, 24th, 32nd, 48th, 64th, 192nd
FINE_UNITS = (12, 16, 8, 6, 4, 3, 1)


def snap(times, grid, step=0.25, tol=0.018):
    """Where each step time would be written on the grid, in 48ths of a beat, or -1 if nowhere. Each step takes the
    coarsest note value that lies within `tol` seconds of it: plain 16ths if possible, otherwise triplets, 24ths,
    32nds ... down to 192nds (so every step ends up within tol of where it sounds). At difficulties that only use quarter or 8th notes (step = 1 or 0.5
    beats) a step not within tol of such a position gets -1: it is dropped, never moved. Swung or laid-back playing
    sits between straight 16ths; forcing it onto them moved steps by up to 40 ms and off the sounds they belonged to."""
    t = np.asarray(times, float)
    pos = grid.beat_at(t) * TICKS
    ticks = np.full(len(t), -1)
    for u in (FINE_UNITS if step <= 0.25 else (int(round(step * TICKS)),)):
        q = np.round(pos / u) * u
        fits = (ticks < 0) & (np.abs(grid.time_at(q / TICKS) - t) <= tol)
        ticks[fits] = q[fits].astype(int)
    return ticks


def quantize(times, strength, grid, step=0.25, allow_triplets=True, tol=0.018):
    """Sorted unique grid positions for a set of step times (see snap). strength and allow_triplets are unused, kept for old callers."""
    ticks = snap(times, grid, step, tol)
    return np.unique(ticks[ticks >= 0])


def chart_rows(steps):
    """steps: [(beat, states[4], hold_beats[4])] with states 0 nothing / 1 tap / 2 hold start -> {tick: 4-char row}.
    A hold always ends at least a 16th before the next note on its own panel; if there is no room it becomes a tap.
    (An end marker and a new note cannot share a cell: the note would overwrite the marker and the hold would never end.)"""
    q = TICKS // 4
    rows, holds = {}, []
    for beat, state, hold in steps:
        tk = int(round(beat * TICKS))
        for p in range(4):
            if state[p]:
                rows.setdefault(tk, ["0"] * 4)[p] = "1"
                if state[p] == 2:
                    holds.append((tk, p, tk + max(int(round(hold[p] * TICKS)), q)))
    for tk, p, end in holds:
        later = [t for t, r in rows.items() if t > tk and r[p] != "0"]
        if later:
            end = min(end, min(later) - q)
        if end > tk:
            rows[tk][p] = "2"
            rows.setdefault(end, ["0"] * 4)[p] = "3"
    return {t: "".join(r) for t, r in sorted(rows.items())}


def notes_block(rows):
    per_bar = 4 * TICKS
    out = []
    for m in range(max(rows) // per_bar + 1 if rows else 1):
        inside = {t - m * per_bar: r for t, r in rows.items() if m * per_bar <= t < (m + 1) * per_bar}
        lines = next(q for q in (4, 8, 12, 16, 24, 32, 48, 64, 96, 192) if all(t % (per_bar // q) == 0 for t in inside))
        out.append("\n".join(inside.get(i * per_bar // lines, "0000") for i in range(lines)))
    return "\n,\n".join(out)


def sm_text(title, artist, music, grid, charts, preview_start=30.0, credit="Step Chart Maker"):
    """charts: [(difficulty name or slot number, meter, rows dict, description)]. Several charts may be named "Edit"."""
    head = (f"#TITLE:{title};\n#SUBTITLE:;\n#ARTIST:{artist};\n#CREDIT:{credit};\n#MUSIC:{music};\n"
            f"#OFFSET:{grid.offset:.4f};\n#SAMPLESTART:{preview_start:.3f};\n#SAMPLELENGTH:15.000;\n#SELECTABLE:YES;\n"
            f"#BPMS:{','.join(f'{b:.3f}={v:.3f}' for b, v in grid.bpms)};\n#STOPS:;\n")
    body = "".join(f"\n#NOTES:\n     dance-single:\n     {(c[3] if len(c) > 3 and c[3] else credit)}:\n     {SLOT_NAMES[c[0]] if isinstance(c[0], int) else c[0]}:\n"
                   f"     {c[1]}:\n     0,0,0,0,0:\n{notes_block(c[2])}\n;\n" for c in charts)
    return head + body


def demo():
    """Round trip: build a chart on an unsteady grid, write it, read it back with the standard `simfile` library,
    and require every note to come back at the time we intended (within 2 ms)."""
    import os, tempfile, simfile
    from simfile.notes import NoteData
    from simfile.timing import TimingData
    from simfile.timing.engine import TimingEngine
    rng = np.random.default_rng(0)
    # steady song at 128 BPM starting 0.31 s in; bar starts on tracked beat 1
    beats = 0.31 + np.arange(200) * 60 / 128 + rng.normal(0, 0.006, 200)
    g, info = tempo_map(beats, beats[1::4], shift=0.0, double_below=0.0)
    assert info["steady"] and abs(info["bpm"] - 128) < 1e-9 and info["bar_phase"] == 1, info
    slipped = beats.copy(); slipped[60:90] += 60 / 128 / 2; slipped = np.delete(slipped, [20, 21, 22, 150])   # off-beat stretch + lost beats
    gs, infos = tempo_map(slipped, beats[1::4], shift=0.0, double_below=0.0)
    assert infos["steady"] and abs(infos["bpm"] - 128) < 1e-9 and abs(float(gs.time_at(3.0)) - 0.31) < 0.004, infos
    assert abs(float(g.time_at(3.0)) - 0.31) < 0.004, g.time_at(3.0)        # tracked beat 0 is chart beat 3
    # a steady song whose beat jumps 40 ms late at beat 121 and stays there; and one that does not
    def clicks(late_from=None, n=240, period=60 / 128, t0=0.31, late=0.04, early=0.0):
        z = np.zeros(int((t0 + n * period + 2) * 100), np.float32)
        for k in range(2 * n):
            z[int(round((t0 + k * period / 2 + (late if late_from is not None and k / 2 >= late_from else early)) * 100))] = 6.0 if k % 2 == 0 else 3.0
        return z
    jj = jump(clicks(121), 0.31, 60 / 128)
    assert jj is not None and abs(jj[2] - jj[1] - 0.04) < 0.008 and abs(jj[0] - (0.31 + 121 * 60 / 128)) < 1.0, jj
    assert jump(clicks(), 0.31, 60 / 128) is None
    assert jump(clicks(121, late=60 / 128 / 4), 0.31, 60 / 128) is None           # a 16th later: a rhythm, not a late clock
    steady = Grid([0.0, 240.0], [0.31, 0.31 + 240 * 60 / 128]); at = lambda b: 0.31 + b * 60 / 128
    gj, ij = jumped(steady, clicks(121), 0.31, 60 / 128, {})
    assert abs(float(gj.time_at(200.0)) - (at(200) + 0.04)) < 0.008 and abs(float(gj.time_at(60.0)) - at(60)) < 0.008 and len(gj.bpms) == 3, (ij, gj.bpms)
    gj, ij = jumped(steady, clicks(60, late=0.0, early=-0.04), 0.31, 60 / 128, {})   # the grid fits the later, longer part: the opening moves, not the rest
    assert abs(float(gj.time_at(200.0)) - at(200)) < 0.008 and abs(float(gj.time_at(20.0)) - (at(20) - 0.04)) < 0.008, (ij, gj.bpms)
    # unsteady song: tempo drifts from 100 to 110 BPM
    ibi = 60 / np.linspace(100, 110, 160)
    beats2 = 0.5 + np.concatenate([[0], np.cumsum(ibi)])
    g2, info2 = tempo_map(beats2, beats2[::4], shift=0.0, double_below=0.0)
    assert not info2["steady"] and np.abs(g2.time_at(np.arange(len(beats2))) - beats2).max() < 0.01
    for grid in (g, g2):
        true_beats = np.array([4, 4.5, 5, 5.25, 5.5, 6, 8, 8 + 1 / 3, 8 + 2 / 3, 9, 12, 13.75])
        times = grid.time_at(true_beats) + rng.normal(0, 0.004, len(true_beats))
        ticks = quantize(times, np.ones(len(times)), grid)
        assert (ticks == np.round(true_beats * TICKS)).all(), ticks / TICKS
        swung = grid.time_at(np.array([20.0, 20.5])) + np.array([0.0, 0.030])   # a laid-back 8th note, 30 ms late
        assert snap(swung, grid, step=0.5).tolist()[1] == -1                    # quarter/8th-only charts drop it rather than move it
        assert abs(float(grid.time_at(snap(swung, grid)[1] / TICKS)) - swung[1]) <= 0.018  # finer charts write it where it sounds
        steps = [(tk / TICKS, [1, 0, 0, 0], [0] * 4) for tk in ticks]
        steps[0] = (4.0, [0, 2, 0, 1], [0, 1.5, 0, 0])                       # a hold with a tap beside it
        rows = chart_rows(steps)
        clash = chart_rows([(0.0, [2, 0, 0, 0], [2.0, 0, 0, 0]), (2.0, [1, 0, 0, 0], [0] * 4), (3.0, [2, 0, 0, 0], [0.25, 0, 0, 0]), (3.25, [1, 0, 0, 0], [0] * 4)])
        assert clash == {0: "2000", 84: "3000", 96: "1000", 144: "1000", 156: "1000"}, clash   # hold cut short; the squeezed one became a tap
        txt = sm_text("t", "a", "x.ogg", grid, [(3, 9, rows)])
        with tempfile.NamedTemporaryFile("w", suffix=".sm", delete=False) as f:
            f.write(txt)
        sf = simfile.open(f.name); os.unlink(f.name)
        eng = TimingEngine(TimingData(sf, sf.charts[0]))
        got = sorted({(round(float(n.beat) * TICKS), n.column, n.note_type.name) for n in NoteData(sf.charts[0])})
        want_ticks = sorted(set(rows))
        assert sorted({t for t, _, _ in got}) == want_ticks
        assert (4 * TICKS, 1, "HOLD_HEAD") in got and (int(5.5 * TICKS), 1, "TAIL") in got and (4 * TICKS, 3, "TAP") in got
        err = max(abs(float(eng.time_at(t / TICKS)) - float(grid.time_at(t / TICKS))) for t in want_ticks)
        assert err < 0.002, err
    print("chart.py self-check passed")


if __name__ == "__main__":
    demo()
