"""The rhythm writer (meta "fill": f6 since 11-17; NOTEBOOK 11-17, "f5", "f6", "the fast writer", "f6 into the
generator"). One network HEARS the song - its sound read straight from the spectrogram, two layers over a window of up
to 256 half bars in which every half bar hears every other - and WRITES each chart's rhythm half bar by half bar, left
to right (four layers that look back only), each level on the chart one level easier. It takes the place of the timing
network's per-level opinion, the sound-start filter, the loudness push, the step-count dial with its drafts and the
stamina budget, and (meta "fill_ends") its own listening layers say where the charts start and end.

Its network requests (src/nets.py), answered by PyTorch here (torch_answers) or by ONNX Runtime in the browser:
  fill_hear  mel [N, 104, 40]: the sound of N half bars (96 slices each, 4 either side; 40 bands, bytes 0-255 as
             float32) -> heard [N, 768], once per song (row 0 = no half bar: all zeros)
  fill_enc   heard [1, 257, 768] (the window's half bars and the one after), below [1, 256, 27] (the easier chart), pos,
             phase [1, 256] int64, slot, meter, pack, fam, code [1] int64, pad [1, 256] (1 = past the chart's end)
             -> e [1, 256, 256], once per window and level
  fill_step  the window so far, one row per half bar: e [1, k, 256], prev, ref, bef [1, k] int64, refsim [1, k, 2];
             level [1] (only so that a new chart is not taken for the old one) -> scores [1, V] of the newest half bar.
             Kept work as for the bar network: nets.unread, nets.step_through; exported as "one new item".
Training: research/scratch/fill.py (LTR=1 POINT=1, WIDE=1 for f6). runs/<name>/writer.npz (the rhythm stock, the style
tables): research/scratch/writer_data.py. Numpy only below build(), so it runs in the browser."""
import zlib
import numpy as np

CTX, S, M, E = 256, 96, 4, 32                 # half bars per window; sound slices per half bar, and either side; heard numbers per position
# Positions per half bar: 24 (12 a beat; f6) or 48 (24 a beat: 32nds and 48ths too; 11-18), read from the network's files
# (writer.npz "P"); the easier chart's inputs per half bar are P + 3 (bars.below_feats).
FILL_SEQ = ("e", "prev", "ref", "refsim", "bef")
TWO_HEAR, TWO_BACK = (1, 0), (1, 1, 1, 0)       # the two-bar writer (f12t): each hearing layer's reach either side, each writing layer's reach back, in half bars
_DATA, _NETS = {}, {}


def data(name):
    if name not in _DATA:
        d = dict(np.load(f"runs/{name}/writer.npz")); d["vp"] = np.maximum(d["vocab"], 0).astype(np.int64); _DATA[name] = d
    return _DATA[name]


def style_for(d, fam, slot, meter, rng):
    """A chart's style (1-8), drawn from the training charts of its family, difficulty and level (fewer than 20: of its
    difficulty and level; then the overall share) - as research/scratch/fill.py level_styles draws it."""
    cnt = next((t for t in (d["fam3"][fam, slot, meter], d["slot2"][slot, meter]) if t.sum() >= 20), None)
    return int(rng.choice(len(d["share"]), p=d["share"] if cnt is None else cnt / cnt.sum())) + 1


def level_of(mel):
    """How loud a song's loud parts are, as the writer hears sound: per 10 ms frame the mean of the log-mel bands, and of
    those the 95th percentile over the song. (Skye, 11-20: "level the songs in the same way. Same highest volume" - the
    loud parts rather than the single loudest instant, which one click would set.) mel [frames, 80]."""
    return float(np.percentile(np.asarray(mel, np.float32).mean(1), 95))


def beat_feats(p, t1, t2, reach=3):
    """The beat finder's sureness at each half bar's two beats (f13, 11-20; Skye: "we have the number may as well pass in").
    p [frames at 50 a second, 2]: its chances of a beat and of a bar start; t1, t2 [n]: seconds of each half bar's first
    and second beat -> [n, 4]: the surest it is of a beat within 60 ms of each, of a bar start within 60 ms of the first,
    and 1 (= told; all zeros = not told)."""
    at = lambda t, ch: np.array([p[max(i - reach, 0):i + reach + 1, ch].max() if 0 <= i < len(p) else 0.0 for i in np.round(np.asarray(t, np.float64) * 50).astype(int)], np.float32)
    return np.stack([at(t1, 0), at(t2, 0), at(t1, 1), np.ones(len(t1), np.float32)], 1)


def loud_of(L):
    """Each half bar's loudness against its own song (f12/f13, 11-20; Skye: "taking stdev of volume or something and
    passing that in, rather than the absolute value"). L [n]: the mean of each half bar's sound bytes in the stored log
    units, over the whole song. -> ([n]: 0 = the song's typical half bar (its median), 1 = its loud ones (95th
    percentile), below 0 = quieter, kept to -4..2; the median; the spread). The median and a percentile rather than the
    mean and standard deviation, which a silent or spoken stretch of a video would drag about."""
    L = np.asarray(L, np.float32); med = float(np.median(L)); spread = max(float(np.percentile(L, 95)) - med, 0.25)
    return np.clip((L - med) / spread, -4, 2).astype(np.float32), med, spread


def end_feats(t):
    """f15 (12-04): seconds from each half bar's start to the end of the audio -> [n, 2]: how near the end, in the last 16 s
    and the last 64 s (1 = that far or farther, 0 = at or past the end)."""
    t = np.clip(np.asarray(t, np.float32), 0, None)
    return np.stack([np.minimum(t, 16) / 16, np.minimum(t, 64) / 64], 1).astype(np.float32)


def fine_told(table, bpm, level, rng):
    """12-07 (NOTEBOOK "Step 1: Smooth told official DDR's fast-step number"): the number f16 is told, drawn for one chart
    from official DDR charts of its tempo and level band. table (meta "fill_fine", fine_reality.py target): "bpm" and
    "levels" band edges, "q"[level band][tempo band] = 40 evenly spaced values of that group's spread. None -> 0."""
    if not table: return 0.0
    q = table["q"][int(np.searchsorted(table["levels"], level, "right"))][int(np.searchsorted(table["bpm"], bpm, "right"))]
    return float(q[rng.integers(len(q))])


def hear(slices, shift=0.0):
    """Generator: [N, 104, 40] uint8 -> the network's hearing of each half bar [N + 1, 768], row 0 = no half bar."""
    x = np.concatenate([np.zeros((1,) + slices.shape[1:], np.uint8), slices]).astype(np.float32); out = []
    if shift: x[1:] += shift                                       # f13: the song moved to the common loudness (in byte steps; row 0 stays "no half bar")
    for a in range(0, len(x), 128):
        out.append((yield "fill_hear", {"mel": x[a:a + 128]})[0])
    return np.concatenate(out)


def write(c, table, seed, d):
    """Generator: one chart's half-bar rhythms (bit k = a step at position k), written left to right. c: twin, alike (the
    earlier half bar that sounds most alike, how alike), allowed (per half bar, the positions it may use), below, slot,
    meter, pack, fam, code, b0 (the first half bar's number in the song)."""
    V = len(d["vocab"]); MASK, NONE = V, V + 1; n = len(c["twin"]); toks = np.full(n, MASK, np.int64); g = np.random.default_rng(seed)
    told = {k: np.array([c[k]], np.int64) for k in ("slot", "meter", "pack", "fam", "code")}
    lean = bool(d.get("lean", 0))                                  # f12 (11-20): a lean network is told the family and the numbers below, nothing else (writer.npz says which it is)
    if lean: told.update({k: np.zeros(1, np.int64) for k in ("slot", "meter", "pack", "code")})
    told["tempo"] = np.array([c["tempo"]], np.float32)             # f8: log2(BPM / 150); networks without the input never read it
    told["dens"] = np.array([c["dens"]], np.float32)               # f10d (11-19): log2(steps a second / 3); likewise
    told["peak"] = np.array([c["peak"]], np.float32)               # f11 (11-20): log2(steps a second in the busiest 2 s / 6); likewise
    told["quiet"] = np.array([c["quiet"]], np.float32)             # f11: the pace in the song's quietest fifth as a share of the chart's own; likewise
    told["fine"] = np.array([c.get("fine", 0.0)], np.float32)      # f16 (12-04): how often a step comes under a quarter beat after the one before (fill.py FINE); 0 = none, as most human charts up to level 19; meta "fill_fine": drawn per chart (fine_told); likewise
    es = []                                                        # the listening layers' output per half bar (c["E"]: the combined model's arrows read it)
    for a in range(0, n, CTX):
        w = min(n - a, CTX); idx = np.zeros(CTX + 1, np.int64); idx[:w] = np.arange(a + 1, a + w + 1); idx[CTX] = a + CTX + 1 if a + CTX < n else 0
        below, pos, phase, pad = np.zeros((1, CTX, c["below"].shape[1]), np.float32), np.zeros((1, CTX), np.int64), np.zeros((1, CTX), np.int64), np.ones((1, CTX), np.float32)
        beat = np.zeros((1, CTX, 4), np.float32); beat[0, :w] = c["beat"][a:a + w]      # f13: the beat finder's sureness per half bar (zeros = not told)
        loud = np.zeros((1, CTX, 1), np.float32); loud[0, :w, 0] = c["loud"][a:a + w]   # each half bar's loudness against its song (loud_of)
        end = np.zeros((1, CTX, 2), np.float32); end[0, :w] = end_feats(c["end"][a:a + w])   # f15: how near the end of the audio (end_feats)
        below[0, :w] = c["below"][a:a + w]; pos[0, :w] = np.minimum(np.arange(a, a + w), 255); phase[0, :w] = (c["b0"] + np.arange(a, a + w)) % 8; pad[0, :w] = 0
        if lean: below[:] = 0; pos[:] = 0; phase %= 2             # no easier chart, no place in the song; which half of the bar only
        e = (yield "fill_enc", dict(told, heard=table[idx][None], below=below, pos=pos, phase=phase, pad=pad, beat=beat, loud=loud, end=end))[0]; es.append(e[0, :w])
        prev, ref, bef = (np.full((1, w), NONE, np.int64) for _ in range(3)); refsim = np.zeros((1, w, 2), np.float32)
        for k in range(w):                                         # a half bar's inputs: only half bars written before it
            j = a + k; tw = int(c["twin"][j]); has = tw >= a
            prev[0, k] = toks[j - 1] if j else MASK; ref[0, k] = toks[tw] if has else NONE; bef[0, k] = toks[j - 2] if j - 2 >= a else NONE
            refsim[0, k] = (np.float32(c["alike"][j]) * has, has)
            if lean: ref[0, k] = NONE; bef[0, k] = NONE; refsim[0, k] = 0      # no pointers to other half bars
            s = (yield "fill_step", {"e": e[:, :k + 1], "prev": prev[:, :k + 1], "ref": ref[:, :k + 1], "refsim": refsim[:, :k + 1], "bef": bef[:, :k + 1],
                                     "level": told["meter"]})[0][0].astype(np.float64)
            s[0] = -1e9                                            # the stock's "other" rhythm (bars.OTHER) is never written
            lp = s - s.max()
            if c.get("cool"): lp = lp / c["cool"]                  # meta "fill_cool" under 1: the draw leans toward the likelier rhythms (unset: a plain draw)
            lp -= np.log(np.exp(lp).sum())
            lp[(d["vp"] & ~c["allowed"][j]) != 0] = -np.inf         # positions this difficulty may not use
            toks[j] = int((lp + g.gumbel(size=V)).argmax())
    c["E"] = np.concatenate(es) if es else np.zeros((0, 256), np.float32)
    return d["vp"][toks]


def rhythms(meta, wanted, grid, mel, seed, title, pack, style, beat=None):
    """Generator (generate.timing_steps): every level's steps -> ([(slot, level, ticks, kept)], the style code of the last
    level). The charts start and end at the first and last frame where the listening layers are 50% sure of a step at the
    hardest level (meta "fill_ends": "song" = the whole song instead, the rule's off switch). Each level in turn, easiest
    first, on the chart of the level before; each chart's style drawn for its level."""
    import bars
    from generate import TICKS, FPS, STYLES
    d = data(meta["fill"]); crc = zlib.crc32(title.encode()); P = int(d.get("P", 24)); tk = 96 // P     # positions per half bar, ticks per position
    shift = (float(d["level"]) - level_of(mel)) * (255 / 12.0) if "level" in d else 0.0      # f13: a network trained on levelled songs hears this one at the same loudness
    code = int(meta.get("style_code") or np.random.default_rng([seed, crc]).choice(len(d["share"]), p=d["share"]) + 1)
    T = len(mel); out = []                                        # the song as the training data stores it (prep_fine.py): 40 bands, bytes; cut(u0, nu): half bars u0.. of the grid, 96 slices each and 4 either side
    m40 = np.clip(np.round((np.asarray(mel, np.float32)[:T].reshape(T, 40, 2).mean(2) + 6.0) * (255 / 12.0)), 0, 255).astype(np.uint8)
    cut = lambda u0, nu: m40[np.clip(np.round(np.asarray(grid.time_at(2.0 * u0 + np.arange(-M, nu * S + M) * (2.0 / S)), float) * FPS).astype(int), 0, T - 1)[np.arange(nu)[:, None] * S + np.arange(S + 2 * M)[None]]]
    if meta.get("fill_ends") == "song":                           # the whole song; the writer alone leaves half bars empty
        sure = np.arange(T)
    else:                                                         # where the writer's own listening layers are 50% sure of a step at the hardest level (11-17)
        na = 2 * (int(np.floor(float(grid.beat_at((T - 1) / FPS)) / 4)) + 1); heard = yield from hear(cut(0, na), shift)
        z = (yield "fill_sure", {"heard": heard[1:], "meter": np.array([max(lv for _, lv in wanted)], np.int64)})[0]
        f = np.round(grid.time_at(tk * np.arange(na * P) / TICKS) * FPS).astype(int)   # each position's frame
        sure = np.unique(f[(z.ravel() >= 0) & (f >= 0) & (f < T)])
    if len(sure) < 8:
        return out, code
    first, last = int(sure[0]) - 4, int(sure[-1]) + 4               # no step before or after these moments
    b0 = max(int(np.floor(float(grid.beat_at(sure[0] / FPS)) / 4)), 0); nb = max(int(np.floor(float(grid.beat_at(sure[-1] / FPS)) / 4)), b0) + 1 - b0
    u0, nu = 2 * b0, 2 * nb; tick = 192 * b0 + tk * np.arange(nu * P)
    fr = np.clip(np.round(grid.time_at(tick / TICKS) * FPS).astype(int), 0, T - 1)
    bits = lambda mk: (mk.reshape(nu, P).astype(np.int64) << np.arange(P)).sum(1)
    sound = cut(u0, nu); table = yield from hear(sound, shift)
    loud = loud_of(sound.astype(np.float32).mean((1, 2)) * (12 / 255) - 6.0)[0]
    told_beat = np.zeros((nu, 4), np.float32)                     # f13: the beat finder's logits [frames at 50 a second, 2] -> its sureness at each half bar's beats (meta "fill_beat": false = not told)
    if int(d.get("beat", 0)) and beat is not None and meta.get("fill_beat", True):
        told_beat = beat_feats(1 / (1 + np.exp(-np.asarray(beat, np.float32))), grid.time_at(2.0 * (u0 + np.arange(nu))), grid.time_at(2.0 * (u0 + np.arange(nu)) + 1.0))
    lt = np.log2(max(60 * (grid.b[-1] - grid.b[0]) / max(grid.t[-1] - grid.t[0], 1e-3), 20.0) / 150.0)   # the grid's tempo, as fill.bpm_of reads a human chart's
    twin, alike = bars.sound_twins(mel, grid.time_at(2.0 * (u0 + np.arange(nu + 1))), u0); prev = None
    for slot, level in sorted(wanted, key=lambda x: x[1]):
        if not meta.get("style_code"):
            code = style_for(d, STYLES[style], slot, level, np.random.default_rng([seed, crc, level, 1]))
        ok = (fr >= first) & (fr <= last)     # inside the chart (Beginner quarter notes and Easy eighths only went on 11-19: off, ours were nearer human charts)
        c = dict(twin=twin, alike=alike, beat=told_beat, loud=loud, end=(T - 1) / FPS - grid.time_at(2.0 * (u0 + np.arange(nu))), allowed=bits(ok), slot=slot, meter=level, pack=pack, fam=STYLES[style], code=code, b0=u0, tempo=lt,
                 dens=np.log2(meta["level_nps"][str(level)] * meta.get("pace_scale", 1.0) / 3.0),      # f10d: the level's typical steps a second (human arcade median), whatever the tempo; "pace_scale" 0.9 = a tenth lighter
                 peak=np.log2(meta.get("level_peak", {}).get(str(level), 6.0) * meta.get("pace_scale", 1.0) / 6.0), quiet=float(meta.get("fill_quiet", 0.5)), cool=meta.get("fill_cool"),      # f11; the draw
                 fine=fine_told(meta.get("fill_fine"), 150 * 2 ** lt, level, np.random.default_rng([seed, crc, level, 2])),   # f16: 0 unless meta "fill_fine"
                 below=np.zeros((nu, P + 3), np.float32) if prev is None else bars.below_feats(prev[0], u0, prev[1], nu, u0, P))
        on = lambda pat: tick[((pat[:, None] >> np.arange(P)) & 1).astype(bool).ravel()]
        pat = yield from write(c, table, [seed, crc, level], d); want = meta["level_nps"][str(level)]
        if meta.get("fill_refit") and len(t := grid.time_at(on(pat) / TICKS)) >= 2:   # NOTEBOOK 11-19 plan C: a chart more than this share off the level's
            got = len(t) / max(float(t[-1] - t[0]), 1.0)                                # steps a second (first step to last, as index.py) is written once
            if abs(np.log2(want / got)) > np.log2(1 + meta["fill_refit"]):             # more, told the density moved by the miss (f10d only: others ignore it)
                c["dens"] += np.log2(want / got); pat = yield from write(c, table, [seed, crc, level], d)
        prev = (pat, level); ticks = on(pat)
        if len(ticks) >= 8:
            out.append((slot, level, ticks, dict(E=c["E"], u0=u0)))
    return out, code


# ---------------------------------------------------------------- PyTorch: the network, and answers to its requests
def build(V, n_packs, point=True, like=False, tempo=False, P=24, dens=False, peak=False, quiet=False, beat=False, loud=False, end=False, fine=False):
    """The network as research/scratch/fill.py trains it (fine_lib.build + the hearing layers; point: the bar-before input;
    like: f7's likeness in ranges). Its training-only parts are built too, so the saved weights load as they are."""
    import torch.nn as nn
    import bars

    ST = S // P; KER, OFF, LEN = (4, M - 2, S) if ST == 4 else (3, M - 1, S + 1)     # as fine_lib: position k sits on slice M + ST k

    class Front(nn.Module):                                      # research/scratch/fine_lib.py Front: each half bar's sound -> P positions x 32 numbers
        def __init__(self, extra, d):
            super().__init__()
            c = lambda i, o, dil=1: [nn.Conv1d(i, o, 5, padding=2 * dil, dilation=dil), nn.GELU()]
            self.conv = nn.Sequential(*c(40, 64), *c(64, 64), *c(64, 64, 2), nn.Conv1d(64, E, KER, stride=ST))
            self.lin = nn.Linear(2 * P * E + extra, d)
            self.level, self.where, self.step = nn.Embedding(26, E), nn.Embedding(P, E), nn.Sequential(nn.Linear(E, 64), nn.GELU(), nn.Linear(64, 1))   # (training's second job)

        def hear(self, x):                                       # [N, 104, 40] stored bytes -> [N, 768]
            h = self.conv[:-1](((x * (12 / 255) - 6.0 - 2.1) / 2.0).transpose(1, 2))
            return self.conv[-1](h[:, :, OFF:OFF + LEN]).transpose(1, 2).flatten(1)      # (flatten, not reshape(len(x), ..): the export keeps any number of rows)

        def steps(self, heard, meter):                           # the listening layers' own step head: [N, 768], level [1] -> step logit per position [N, 24]
            return self.step(heard.unflatten(-1, (P, E)) + self.level(meter)[:, None, :] + self.where.weight).squeeze(-1)   # (meter [1]: one level for every row)

    m = bars.build(V, n_packs, P, P + 3, 256, 4, 4, 0.1, C=1); m.feat = Front(P + 3, 256)
    m.enc = nn.TransformerEncoder(nn.TransformerEncoderLayer(256, 4, 1024, 0.1, "gelu", batch_first=True, norm_first=True), 2)
    if point:
        m.more = nn.ModuleList([nn.Embedding(V + 2, 256) for _ in range(3)]); m.sim2 = nn.Linear(2, 256)
    if like:
        m.likebin = nn.Embedding(12, 256)
    if tempo:
        m.tempo = nn.Linear(1, 256)                              # f8: the song's tempo
    if dens:                                                     # f10d: the chart's steps a second (only with tempo: enc takes them in that order)
        assert tempo; m.dens = nn.Linear(1, 256)
    if peak: m.peak = nn.Linear(1, 256)                           # f11: the chart's busiest 2 seconds
    if quiet: m.quiet = nn.Linear(1, 256)                         # f11: how sparse it is in the song's quietest fifth
    if beat: m.beat = nn.Linear(4, 256)                           # f13: the beat finder's sureness per half bar
    if loud: m.loud = nn.Linear(1, 256)                           # each half bar's loudness against its song
    if end: m.end = nn.Linear(2, 256)                             # f15: how near the end of the audio
    if fine: m.fine = nn.Linear(1, 256)                           # f16: how often the chart steps under a quarter beat apart
    return m


def load(name):
    """runs/<name>/best.pt on the CPU, ready to write (kept per name)."""
    if name not in _NETS:
        import torch
        from place3 import PACK_INDEX
        saved = torch.load(f"runs/{name}/best.pt", map_location="cpu", weights_only=False); ck = saved["model"]
        arr = {k[4:]: v for k, v in ck.items() if k.startswith("arr.")}; ck = {k: v for k, v in ck.items() if not k.startswith("arr.")}   # a combined model's arrow part
        m = build(ck["out.weight"].shape[0], len(PACK_INDEX), any(k.startswith("more.") for k in ck), any(k.startswith("likebin.") for k in ck), "tempo.weight" in ck, ck["feat.where.weight"].shape[0], "dens.weight" in ck, "peak.weight" in ck, "quiet.weight" in ck, "beat.weight" in ck, "loud.weight" in ck, "end.weight" in ck, "fine.weight" in ck)
        m.load_state_dict(ck); m.two = bool(saved.get("two"))       # f12t: hears and builds on two bars only (TWO in research/scratch/fill.py)
        if arr:
            from arrows import ArrowPart
            m.arr = ArrowPart(); m.arr.load_state_dict(arr)
        _NETS[name] = m.eval()
    return _NETS[name]


def enc(m, heard, below, pos, phase, slot, meter, pack, fam, code, pad, tempo=None, dens=None, peak=None, quiet=None, beat=None, loud=None, end=None, fine=None):
    """fill_enc in PyTorch (also what src/export_onnx.py exports)."""
    import torch
    L = heard.shape[1] - 1
    told = (m.slot(slot) + m.meter(meter) + m.pack(pack) + m.fam(fam) + m.code(code) + (m.tempo(tempo[:, None]) if hasattr(m, "tempo") else 0) +
            (m.dens(dens[:, None]) if hasattr(m, "dens") else 0) + (m.peak(peak[:, None]) if hasattr(m, "peak") else 0) + (m.quiet(quiet[:, None]) if hasattr(m, "quiet") else 0) +
            (m.fine(fine[:, None]) if hasattr(m, "fine") else 0)).unsqueeze(1)
    e = m.feat.lin(torch.cat([heard[:, :L], heard[:, 1:], below], -1)) + m.pos(pos) + m.phase(phase) + told
    if hasattr(m, "beat"): e = e + m.beat(beat)
    if hasattr(m, "loud"): e = e + m.loud(loud)
    if hasattr(m, "end"): e = e + m.end(end)
    if getattr(m, "two", False):                                  # each hearing layer's reach limited, as it was trained (fill.py HEAR)
        d = torch.arange(L)[:, None] - torch.arange(L)[None]
        for layer, w in zip(m.enc.layers, TWO_HEAR): e = layer(e, src_mask=torch.zeros(L, L).masked_fill(d.abs() > w, float("-inf")))
        return e
    return m.enc(e, src_key_padding_mask=pad > 0.5)


def step_in(m, e, prev, ref, refsim, bef):
    """What the writing layers are given for each half bar (the order of the sums as in training)."""
    h = e + m.prev(prev) + m.ref(ref) + m.refsim(refsim)
    if hasattr(m, "likebin"):
        h = h + m.likebin(((refsim[..., 0] * 10).floor().clamp(-1, 9) + 2).long() * (refsim[..., 1] > 0).long())
    return h + m.more[0](bef) if hasattr(m, "more") else h


def torch_answers(m):
    """{request name: run(x) -> outputs} for generate.fast_runner; fill_step keeps its earlier work (nets.unread)."""
    import torch
    from nets import unread, step_through
    st, kv = {}, [None] * len(m.tf.layers)
    ten = lambda v: torch.from_numpy(np.ascontiguousarray(v))

    def step(x):
        lo, n = unread(st, x, FILL_SEQ)
        if not n:
            kv[:] = [None] * len(kv)
        with torch.no_grad():
            h = step_through(m.tf.layers, step_in(m, *(ten(x[k][:, lo:]) for k in FILL_SEQ)), kv, n, back=TWO_BACK if getattr(m, "two", False) else None)
            return [m.out(m.norm(h[:, -1])).numpy()]

    told = [k for k in ("tempo", "dens", "peak", "quiet", "beat", "loud", "end", "fine") if hasattr(m, k)]      # by name: a network may have a later one without an earlier one (11-20: f12l has "loud", no "beat")

    def plain(f, names):
        def run(x):
            with torch.no_grad():
                return [f(*(ten(x[k]) for k in names)).numpy()]
        return run
    return {"fill_hear": plain(m.feat.hear, ["mel"]), "fill_step": step, "fill_sure": plain(m.feat.steps, ["heard", "meter"]),
            "fill_enc": plain(lambda *a: enc(m, *a[:10], **dict(zip(told, a[10:]))), ["heard", "below", "pos", "phase", "slot", "meter", "pack", "fam", "code", "pad"] + told)}
