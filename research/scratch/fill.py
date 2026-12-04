"""A whole chart's rhythm SHAPED TOGETHER (NOTEBOOK 11-17, "frontier: whole-song models"; Skye: "I do want the whole thing
to be shaped together, not one phrase at a time"). The merged network of train_fine.py - it hears the song itself
(fine_lib.Front on data/bars24hf), no timing network - but trained to FILL IN hidden half bars from everything around
them, earlier and later (a discrete "masked" diffusion; mask_bars.py of 11-15 on whole bars was the first probe), and a
chart is written by starting with every half bar hidden and settling them over a number of passes.
  train    half bars hidden at random (a share between 5% and 100% of a chart), the network guesses them; and the second
           job of train_fine.py (which positions carry a step, from the listening layers alone). Windows of 256 half
           bars: 97% of charts whole.
  eval     the 382 validation charts of free_run.py, chained the same way (each level on the network's own easier chart),
           same measures, and one more: half bars written exactly as the earlier half bar that sounds most alike. Ways of settling, all from the one network, all at draw 1.0:
             once         everything in one pass (each half bar on its own: no shaping)
             rand16 / conf16 / ltr16    16 passes, an equal share settled per pass: at random / the ones the network is
                          surest of first / left to right
             conf64       the same in 64 passes
             conf0 / ltr0 one half bar per pass: surest first / left to right
           and  ar:<name> a left-to-right network of train_fine.py through this script's chain and scorer - it must give
                          what free_run.py gives for it (the check on this harness)
  python research/scratch/fill.py train <name> [steps]                        (BATCH=4 DEV=cpu: a trial on the processor)
  python research/scratch/fill.py eval <name> <way> [<way> ...] [songs=120] [seeds=2] [panel=val|valx]
  WIDE=1 ... train: on the wider set as well (prep_fine.py extra); panel=valx: validation songs only the wider set has"""
import sys, os, math, pickle, time, pathlib
sys.path[:0] = ["src", "research/scratch"]
import numpy as np, torch, torch.nn.functional as F
import bars, halfbar, fine_lib
from place3 import PACK_INDEX
dev = torch.device(os.environ.get("DEV", "mps")); P, CTX, DATA = fine_lib.P, 256, fine_lib.DATA     # GRID=48 (11-18): 48 positions a half bar, data/bars48hf
ck0 = torch.load("runs/s_base/best.pt", map_location="cpu", weights_only=False); vocab, st = ck0["vocab"], ck0["styles"]      # the stock and styles of today's networks
if P != 24:
    vocab = np.load(f"{DATA}/stock.npz")["vocab"]                 # the finer grid's own stock (prep_fine48.py); the styles stay s_base's, read off each chart's 24-position rhythms
V = len(vocab); tok_of = {int(k): i for i, k in enumerate(vocab)}; MASK, NONE, EXTRA = V, V + 1, P + 3; vp = np.maximum(vocab, 0).astype(np.int64)
BITS = torch.from_numpy(fine_lib.bits_of(vp)); EMPTY_TOK = tok_of[0]
key = lambda r: (r["song"], r["slot"], int(r["meter"]), int(r["b0"]), len(r["pat"]))
CODE = os.environ.get("CODE", "")               # how a chart's style is chosen when writing: "" = one per song by overall share (as the generator has done), "level" = level_styles(), "none" = none told
OWN = os.environ.get("OWN", "")                 # evaluate only: "code" and/or "below" = told the human chart's own style / given the human's easier chart
LTR = bool(os.environ.get("LTR"))               # f5: the whole song HEARD at once (2 layers: every half bar hears every other, and sees the whole easier chart), the chart WRITTEN
                                                # left to right (4 layers that look backwards only) - every draw exact, no settling order (set by load() from the saved network)
POINT = bool(os.environ.get("POINT"))     # f4: each half bar is also handed the bar before, the bar after and its later sound-alike (set by load() from the saved network)
LIKE = bool(os.environ.get("LIKE"))       # f7: how alike the earlier sound-alike is, also as one of 11 ranges (below 0, then tenths) with its own learned input (set by load())
TEMPO = bool(os.environ.get("TEMPO"))   # f8 (11-18): told the song's tempo, log2(BPM / 150), one number per chart (set by load())
DENS = bool(os.environ.get("DENS"))     # f10d (11-19): told the chart's steps a second, log2(nps / 3), one number per chart; needs TEMPO (set by load())
PEAK = bool(os.environ.get("PEAK"))     # f11 (11-20): told the chart's busiest 2 seconds, log2(steps a second / 6), one number per chart (set by load())
QUIET = bool(os.environ.get("QUIET"))   # f11: told how sparse the chart is in the song's quietest fifth - its pace there as a share of its own, 0-1.5 (set by load())
LEAN = bool(os.environ.get("LEAN"))     # f12 (11-20): told only tempo, pace, busiest 2 s, quiet share and family; no level, difficulty, style code, release, easier chart, pointers or place (kept in the saved file; set by load())
TWO = bool(os.environ.get("TWO"))       # f12t: each half bar hears only itself, the one before and the two after, and builds on what was written in the three before it (two bars each way; kept in the saved file)
HEAR, BACK = (1, 0), (1, 1, 1, 0)       # TWO: how far each hearing layer reaches either side, and each writing layer back, in half bars
def band(L, back, ahead, device):       # an attention mask: half bar i may look at j when -ahead <= i - j <= back
    d = torch.arange(L, device=device)[:, None] - torch.arange(L, device=device)[None]
    return torch.zeros(L, L, device=device).masked_fill((d > back) | (d < -ahead), float("-inf"))
LEVEL = bool(os.environ.get("LEVEL"))   # f13 (11-20): every song's sound moved to one loudness (its loud parts to the training median: prep_level.py); kept in the saved file
LOUD = bool(os.environ.get("LOUD"))     # 11-20: per half bar, its loudness against its own song (writer.loud_of: 0 = the song's typical half bar, 1 = its loud ones); set by load()
BEAT = bool(os.environ.get("BEAT"))     # f13: per half bar, the beat finder's sureness at its two beats and of a bar start (prep_beatfeat.py); not told for 15% of training charts (set by load())
SELF = float(os.environ.get("SELF", 0)) # f14, training only: after 1,000 rounds, this share of the half bars a chart is continued from are the network's own draws, not the human's
END = bool(os.environ.get("END"))       # f15 (12-04): per half bar, how near the end of the audio it starts (writer.end_feats); set by load()
FINE = bool(os.environ.get("FINE"))     # f16 (12-04): told per chart how often it puts a step under a quarter beat after the one before (fine_share); writer.py tells 0; set by load()
NOISE = float(os.environ.get("NOISE", 0))       # f15, training only: the share of made stretches cut from steady loud noise (data/nonmusic/noise_*: hiss, rumble, swells, crowd) rather than the 11-20 scenes
INSERT = float(os.environ.get("INSERT", 0))     # f11, training only: the chance that a chart is given a made stretch without music (data/nonmusic), empty in the chart
EXTRAS = lambda: [k for k, on in (("tempo", TEMPO), ("dens", DENS), ("peak", PEAK), ("quiet", QUIET), ("fine", FINE)) if on]     # the told numbers, in the order pack_rows appends them
_BPM, _NPS = {}, {}
def bpm_of(song):
    """A song's tempo as its human charts state it: beats over seconds between the first and last step of its first chart."""
    if not _BPM:
        for s in pickle.load(open("data/index.pkl", "rb")):
            c = next((c for c in s["charts"] if c["is_step"].sum() >= 2), None)
            if c is not None:
                b, t = np.asarray(c["beat"], np.float64)[c["is_step"]], np.asarray(c["t"], np.float64)[c["is_step"]]
                _BPM[s["id"]] = 60 * (b[-1] - b[0]) / max(t[-1] - t[0], 1e-3)
    return _BPM.get(song, 150.0)
def nps_of(r):
    """The human chart's steps a second, first step to last (data/index.pkl, as level_nps is counted)."""
    if not _NPS:
        for s in pickle.load(open("data/index.pkl", "rb")):
            for c in s["charts"]:
                _NPS.setdefault((s["id"], int(c["slot"]), int(c["meter"])), c["nps"])
    k = (r["song"], int(r["slot"]), int(r["meter"]))      # (37 of 23,106 rows have no index chart of that level: estimated from the row and the tempo)
    return _NPS[k] if k in _NPS else sum(bin(int(x)).count("1") for x in r["pat"] if x > 0) / (2.0 * len(r["pat"])) * bpm_of(r["song"]) / 60
like_in = lambda m, s: m.likebin(((s[..., 0] * 10).floor().clamp(-1, 9) + 2).long() * (s[..., 1] > 0).long()) if LIKE else 0     # s: pack_rows' refsim (likeness, has one)


_KEPT = {}
def _LEVELS():
    if "lv" not in _KEPT: _KEPT["lv"] = pickle.load(open(f"{DATA}/level.pkl", "rb"))
    return _KEPT["lv"]
def _BEATS():
    if "bt" not in _KEPT: _KEPT["bt"] = pickle.load(open(f"{DATA}/beat.pkl", "rb"))
    return _KEPT["bt"]


def later_twin(twin, alike):
    """Per half bar: the later half bar that names it as its sound-alike (the most alike, if several), -1 if none; how alike."""
    twin = np.asarray(twin); o = np.argsort(alike, kind="stable"); o = o[twin[o] >= 0]; t2 = np.full(len(twin), -1, np.int64); a2 = np.zeros(len(twin), np.float32)
    t2[twin[o]] = o; a2[twin[o]] = np.asarray(alike)[o]            # the most alike is written last and stays
    return t2, a2


def prepare(rows):
    twins = None if "twin" in rows[0] else pickle.load(open(f"{DATA}/sound_twins.pkl", "rb")); bars.link(rows, P)      # (whole-song rows carry their own: prep_whole.py)
    for r in rows:
        r["tok"] = np.array([tok_of.get(int(x), 0) if x >= 0 else 0 for x in r["pat"]], np.int64); p24 = r.get("pat24", r["pat"])
        r["code"] = bars.style_code(p24[r["span"][0]:r["span"][0] + r["span"][1]] if "span" in r else p24, r["slot"], st, 24)      # the style of the human's chart, not of the unstepped stretches around it
        if twins is not None: r["twin"], r["alike"] = twins[key(r)]
        r["idx"] = r["feats"][:, 0, 0].astype(np.float32); r["twin2"], r["alike2"] = later_twin(r["twin"], r["alike"])
        r["lt"] = np.float32(np.log2(max(bpm_of(r["song"]), 20.0) / 150.0))
        if DENS: r["ld"] = np.float32(np.log2(max(nps_of(r), 0.05) / 3.0))
        if PEAK: r["lp"] = np.float32(np.log2(max(r["peak"], 0.5) / 6.0))
        if QUIET: r["lq"] = np.float32(min(max(r["quiet"], 0.0), 1.5))
        if LEVEL: r["gain"] = np.float32(_LEVELS()["ref"] - _LEVELS()["song"][r["song"]])
        if LOUD:
            import writer
            if "ld" not in _KEPT: _KEPT["ld"] = np.load(f"{DATA}/loud.npy")
            r["loud"], r["lmed"], r["lspread"] = writer.loud_of(_KEPT["ld"][r["idx"].round().astype(np.int64)])
        if END: r["tend"] = seconds_to_end(r)
        if FINE: r["lf"] = np.float32(np.sqrt(fine_share(r["pat"], r.get("span"))))      # (square root: one half bar in 50 is 0.14, not 0.02)
        if BEAT: b = _BEATS().get(key(r)); r["beat"] = np.zeros((len(r["pat"]), 4), np.float32) if b is None else b.astype(np.float32) / 255


def fine_share(pat, span=None):
    """The share of a chart's stepped half bars holding a step under a quarter beat (6 of 48 positions) after the one
    before, inside the half bar or across the join; a half bar off the grid (-1: finer than 24 a beat) counts as one.
    pat: 48-position rhythms per half bar; span: the human's own chart (whole-song rows)."""
    pat = np.asarray(pat, np.int64)
    if span is not None: pat = pat[span[0]:span[0] + span[1]]
    j, k = np.nonzero(((np.maximum(pat, 0)[:, None] >> np.arange(48)) & 1).astype(bool)); p = 48 * j + k
    hb = set(j[1:][np.diff(p) < 6].tolist()) | set(np.nonzero(pat < 0)[0].tolist())
    return len(hb) / max(int((pat != 0).sum()), 1)


def seconds_to_end(r):
    """Per half bar of a whole-song row: seconds from its start to the end of the audio, on the clock of the chart of
    this level (data/index.pkl; the audio's length from data/feat). As prep_whole.py counts them."""
    if "ix" not in _KEPT: _KEPT["ix"] = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
    s = _KEPT["ix"][r["song"]]; c = next((c for ok in (lambda c: c["slot"] == r["slot"] and c["meter"] == r["meter"], lambda c: c["slot"] == r["slot"], lambda c: True) for c in s["charts"] if ok(c)), None)      # (37 rows have no chart of their level: one of the song's others)
    end = (np.load(f"data/feat/{r['song']}.npy", mmap_mode="r").shape[0] - 1 - s["lag"]) / 100
    gb = 2.0 * (r["b0"] + np.arange(len(r["pat"]))); spb = 60 / c["bpm_max"]; rb, rt = c["beat"], c["t"]
    return (end - np.where(gb < rb[0], rt[0] - (rb[0] - gb) * spb, np.where(gb > rb[-1], rt[-1] + (gb - rb[-1]) * spb, np.interp(gb, rb, rt)))).astype(np.float32)


_NM = {}
def with_insert(r, g, dyn):
    """A copy of prepared chart r with one made stretch without music put in at a bar line (anywhere from before its first
    half bar to after its last): K half bars (1-24 bars, mostly short, at most about 60 s) whose sound is cut from
    data/nonmusic/stream.npy at the song's tempo (prep_nonmusic.py: speech, everyday sounds, near-silence, at many
    loudnesses) and whose rhythm is the empty one, in this chart and in the easier chart it is shown. The cut sound is
    appended to dyn (the batch's made half bars: fine_lib.dynamic). The told pace stays the chart's own."""
    if not _NM:
        _NM["x"] = np.load("data/nonmusic/stream.npy", mmap_mode="r"); _NM["scenes"] = np.load("data/nonmusic/scenes.npy")      # [frames, 40] as the store's bytes; [scenes, 2] first frame, frames
        if NOISE: _NM["nx"], _NM["nscenes"], _NM["nnb"] = np.load("data/nonmusic/noise_stream.npy", mmap_mode="r"), np.load("data/nonmusic/noise_scenes.npy"), np.load("data/nonmusic/noise_beats.npy", mmap_mode="r")
    S, M = fine_lib.S, fine_lib.M; n = len(r["tok"]); hb = 120.0 / max(bpm_of(r["song"]), 20.0)                           # seconds a half bar
    K = 2 * int(min(g.geometric(0.16), 24, max(int(30 / hb), 1))); j = 2 * int(g.integers(0, n // 2 + 1)); j = min(max(j - int(r["b0"] + j) % 2, 0), n)
    src = "n" if NOISE and g.random() < NOISE else ""            # (no draw at all without NOISE: the 11-20 recipe unchanged)
    sc = _NM[src + "scenes"][int(g.integers(len(_NM[src + "scenes"])))]; need = int(np.ceil((K * hb + 0.2) * 100))
    while sc[1] < need: sc = _NM[src + "scenes"][int(g.integers(len(_NM[src + "scenes"])))]
    t0 = (sc[0] + int(g.integers(0, sc[1] - need + 1))) / 100.0 + 0.1
    fr = np.round((t0 + (np.arange(K)[:, None] * S + np.arange(S + 2 * M)[None] - M) * (hb / S)) * 100).astype(np.int64)
    num = fine_lib.DYN + sum(len(d) for d in dyn) + np.arange(K); dyn.append(np.asarray(_NM[src + "x"][fr]))
    q = dict(r); cat = lambda a, mid: np.concatenate([a[:j], mid, a[j:]])
    q["tok"] = cat(r["tok"], np.full(K, EMPTY_TOK, np.int64)); q["idx"] = cat(r["idx"], num.astype(np.float32)).astype(np.float32)
    q["twin"] = cat(np.where(np.asarray(r["twin"]) >= j, np.asarray(r["twin"]) + K, r["twin"]), np.full(K, -1)); q["alike"] = cat(np.asarray(r["alike"], np.float32), np.zeros(K, np.float32))
    q["twin2"], q["alike2"] = later_twin(q["twin"], q["alike"])
    e = np.zeros((K, P + 3), np.float32)
    if r["below"][:, P].any(): e[:, P] = 1; e[:, P + 1] = 1; e[:, P + 2] = r["below"][:, P + 2].max()                      # the easier chart is there, and empty too
    q["below"] = cat(r["below"], e); q["ins"] = (j, K); q["noise"] = bool(src)
    if END:                                                        # the made stretch lengthens the audio: earlier half bars lie further from its end
        tj = r["tend"][j] if j < n else r["tend"][-1] - hb; q["tend"] = np.concatenate([r["tend"][:j] + K * hb, tj + (K - np.arange(K)) * hb, r["tend"][j:]]).astype(np.float32)
    if LOUD: q["loud"] = cat(r["loud"], np.clip((dyn[-1].astype(np.float32).mean((1, 2)) * (12 / 255) - 6.0 - r["lmed"]) / r["lspread"], -4, 2).astype(np.float32))      # the made stretch against the song it is put into
    if BEAT:
        if "nb" not in _NM: _NM["nb"] = np.load("data/nonmusic/stream_beats.npy", mmap_mode="r")      # the beat finder on the scenes, 50 frames a second, as bytes
        import writer
        q["beat"] = cat(r["beat"], writer.beat_feats(np.asarray(_NM[src + "nb"][int(t0 * 50) - 4:int((t0 + K * hb) * 50) + 8], np.float32) / 255, 4 / 50 + np.arange(K) * hb, 4 / 50 + np.arange(K) * hb + hb / 2))
    if "span" in r: q["span"] = (r["span"][0] + (K if j <= r["span"][0] else 0), r["span"][1] + (K if r["span"][0] < j < r["span"][0] + r["span"][1] else 0))
    return q


def level_styles():
    """-> draw(family, difficulty, level, rng): a style for a chart, drawn from the TRAINING charts of that family, difficulty
    and level (fewer than 20 of them: that difficulty and level in any family; then the overall share)."""
    tr = pickle.load(open(f"{DATA}/train.pkl", "rb")); T = {}
    for r in tr:
        c = bars.style_code(r.get("pat24", r["pat"]), r["slot"], st, 24) - 1
        for k in ((int(r["style"]), int(r["slot"]), int(r["meter"])), (int(r["slot"]), int(r["meter"]))): T.setdefault(k, np.zeros(bars.NSTYLE))[c] += 1
    def draw(fam, slot, meter, rng):
        cnt = next((T[k] for k in ((fam, slot, meter), (slot, meter)) if k in T and T[k].sum() >= 20), None)
        return int(rng.choice(bars.NSTYLE, p=st["share"] if cnt is None else cnt / cnt.sum())) + 1
    return draw


def net():
    m = fine_lib.build(V, len(PACK_INDEX), P, EXTRA, 256, 4 if LTR else 6, C=1)
    if LTR:
        m.enc = torch.nn.TransformerEncoder(torch.nn.TransformerEncoderLayer(256, 4, 1024, 0.1, "gelu", batch_first=True, norm_first=True), 2)
    if POINT:
        m.more = torch.nn.ModuleList([torch.nn.Embedding(V + 2, 256) for _ in range(3)]); m.sim2 = torch.nn.Linear(2, 256)
    if LIKE:
        m.likebin = torch.nn.Embedding(12, 256)
    if TEMPO:
        m.tempo = torch.nn.Linear(1, 256)
    if DENS:
        assert TEMPO; m.dens = torch.nn.Linear(1, 256)
    if PEAK: m.peak = torch.nn.Linear(1, 256)
    if QUIET: m.quiet = torch.nn.Linear(1, 256)
    if BEAT: m.beat = torch.nn.Linear(4, 256)
    if LOUD: m.loud = torch.nn.Linear(1, 256)
    if END: m.end = torch.nn.Linear(2, 256)
    if FINE: m.fine = torch.nn.Linear(1, 256)
    m.feat.levelled = LEVEL
    return m.to(dev)


def load(name):
    """The trained network `name`, ready to write; with the extra pointers if it was trained with them."""
    global POINT, LTR, LIKE, TEMPO, DENS, PEAK, QUIET, LEAN, TWO, LEVEL, BEAT, LOUD, END, FINE
    saved = torch.load(f"runs/{name}/best.pt", map_location="cpu", weights_only=False); ck = saved["model"]; LEAN, TWO, LEVEL, BEAT = bool(saved.get("lean")), bool(saved.get("two")), bool(saved.get("level")), "beat.weight" in ck; LOUD = "loud.weight" in ck; END = "end.weight" in ck; FINE = "fine.weight" in ck; POINT = any(k.startswith("more.") for k in ck); LTR = any(k.startswith("enc.") for k in ck); LIKE = any(k.startswith("likebin.") for k in ck); TEMPO = "tempo.weight" in ck; DENS = "dens.weight" in ck; PEAK = "peak.weight" in ck; QUIET = "quiet.weight" in ck
    m = net(); m.load_state_dict(ck); m.eval(); return m


def run(m, x):
    """bars.Bars with nothing hidden from view: every half bar sees every other. x: pack_rows' list."""
    m.feat.meter = x[7]
    if LTR:                                                         # heard both ways, written looking backwards only; x[1] is then the half bar BEFORE (pack_rows)
        meta = m.slot(x[6]) + m.meter(x[7]) + m.pack(x[8]) + m.fam(x[9]) + m.code(x[10]); ex = EXTRAS()
        for i, k in enumerate(ex): meta = meta + getattr(m, k)(x[len(x) - len(ex) + i][:, None])      # (added one after another, in f10d's order: tempo, then pace)
        meta = meta.unsqueeze(1)
        e = m.feat(x[0]) + m.pos(x[4]) + m.phase(x[5]) + meta; L = e.shape[1]
        if BEAT: e = e + m.beat(m.feat.beat_in)
        if LOUD: e = e + m.loud(m.feat.loud_in)
        if END: e = e + m.end(m.feat.end_in)
        if TWO:                                                     # two bars: each layer's reach limited (what lies past the chart's end is "no half bar", heard as such)
            for layer, w in zip(m.enc.layers, HEAR): e = layer(e, src_mask=band(L, w, w, e.device))
        else: e = m.enc(e, src_key_padding_mask=x[11])
        h = e + m.prev(x[1]) + m.ref(x[2]) + m.refsim(x[3]) + like_in(m, x[3])
        if POINT: h = h + m.more[0](x[12])
        if TWO:
            for layer, k in zip(m.tf.layers, BACK): h = layer(h, src_mask=band(L, k, 0, h.device))
            return m.out(m.norm(h))
        return m.out(m.norm(m.tf(h, mask=torch.triu(torch.full((L, L), float("-inf"), device=h.device), 1))))    # (padding lies after the chart: never looked at)
    h = m.feat(x[0]) + m.prev(x[1]) + m.ref(x[2]) + m.refsim(x[3]) + like_in(m, x[3]) + m.pos(x[4]) + m.phase(x[5])
    if POINT:
        h = h + m.more[0](x[12]) + m.more[1](x[13]) + m.more[2](x[14]) + m.sim2(x[15])
    h = h + (m.slot(x[6]) + m.meter(x[7]) + m.pack(x[8]) + m.fam(x[9]) + m.code(x[10])).unsqueeze(1)
    return m.out(m.norm(m.tf(h, src_key_padding_mask=x[11])))


def pack_rows(rows, toks, a0s, drop=None, code=None):
    """Network inputs for windows of charts. toks: per chart, its half bars as known so far (MASK where hidden)."""
    B = len(rows); L = CTX      # always the full window: on this GPU every new batch length is compiled and kept, and training ran out of memory inside 300 steps
    feat = np.zeros((B, L, 2 * P + EXTRA), np.float32); tok = np.full((B, L), MASK, np.int64); ref = np.full((B, L), NONE, np.int64); refsim = np.zeros((B, L, 2), np.float32)
    pos = np.zeros((B, L), np.int64); phase = np.zeros((B, L), np.int64); pad = np.ones((B, L), bool); meta = np.zeros((5, B), np.int64)
    bef, aft, ref2 = (np.full((B, L), NONE, np.int64) for _ in range(3)); sim2 = np.zeros((B, L, 2), np.float32)
    for i, (r, t, a) in enumerate(zip(rows, toks, a0s)):
        n = min(len(r["tok"]) - a, L); idx = np.r_[r["idx"], 0.0]
        feat[i, :n, 0] = idx[a:a + n]; feat[i, :n, P] = idx[a + 1:a + n + 1]         # the store numbers of this half bar and the next (fine_lib.Front)
        feat[i, :n, 2 * P:] = 0 if (drop is not None and drop[i, 0]) else r["below"][a:a + n]
        if LOUD: feat[i, :n, 6] = r["loud"][a:a + n]
        if END: import writer; feat[i, :n, 7:9] = writer.end_feats(r["tend"][a:a + n])
        if LEVEL: feat[i, :n, 1] = r["gain"]                       # (slots 1-5 of a half bar's row were unused: the level shift, the beat finder's four numbers)
        if BEAT and not (drop is not None and drop.shape[1] > 3 and drop[i, 3]): feat[i, :n, 2:6] = r["beat"][a:a + n]
        tok[i, :n] = np.r_[t[a - 1] if a else MASK, t[a:a + n - 1]] if LTR else t[a:a + n]; pad[i, :n] = False      # LTR: what the network is shown at a half bar is the one before it
        tw = r["twin"][a:a + n]; has = tw >= a                    # the earlier half bar that sounds most alike, if it lies inside the window
        ref[i, :n] = np.where(has, t[np.maximum(tw, 0)], NONE); refsim[i, :n] = np.stack([r["alike"][a:a + n] * has, has], 1)
        pos[i, :n] = np.minimum(np.arange(a, a + n), 255); phase[i, :n] = (r["b0"] + np.arange(a, a + n)) % 8
        if POINT:                                                   # as known so far, inside the window: one bar before, one bar after, the later sound-alike
            j = np.arange(a, a + n); at = lambda q, ok: np.where(ok, t[np.clip(q, 0, len(t) - 1)], NONE); t2 = r["twin2"][a:a + n]; has2 = (t2 >= a) & (t2 < a + n)
            bef[i, :n] = at(j - 2, j - 2 >= a)
            if not LTR: aft[i, :n] = at(j + 2, j + 2 < a + n); ref2[i, :n] = at(t2, has2); sim2[i, :n] = np.stack([r["alike2"][a:a + n] * has2, has2], 1)    # (nothing later is ever shown to a left-to-right network)
        meta[:, i] = [r["slot"], r["meter"], 0 if (drop is not None and drop[i, 1]) else r["pack"], r["style"], 0 if (drop is not None and drop[i, 2]) else r["code"] if code is None else code[i]]
    if LEAN:                                                        # nothing told but the family (and tempo, pace, peak, quiet below); which half of the bar, not which bar of four
        feat[..., 2 * P:] = 0; ref[:] = NONE; refsim[:] = 0; pos[:] = 0; phase %= 2; meta[[0, 1, 2, 4]] = 0; bef[:] = NONE; aft[:] = NONE; ref2[:] = NONE; sim2[:] = 0
    ten = lambda z: torch.from_numpy(z).to(dev)
    return [ten(feat), ten(tok), ten(ref), ten(refsim), ten(pos), ten(phase)] + [ten(z) for z in meta] + [ten(pad)] + ([ten(bef), ten(aft), ten(ref2), ten(sim2)] if POINT else []) + \
        [ten(np.array([r[{"tempo": "lt", "dens": "ld", "peak": "lp", "quiet": "lq", "fine": "lf"}[k]] for r in rows], np.float32)) for k in EXTRAS()]


def train(name, steps):
    wide = bool(os.environ.get("WIDE")); fine_lib.use(("val", "train", "extra") if wide else ("val", "train"))     # WIDE=1: and the songs only the wider set has
    tr, va = (pickle.load(open(f"{DATA}/{s}.pkl", "rb")) for s in ("train", "val")); tr = tr + (pickle.load(open(f"{DATA}/extra.pkl", "rb")) if wide else [])
    va = va[:int(os.environ.get("VALN", len(va)))]                 # (VALN: fewer validation charts, for a quick trial)
    print(f"{len(tr)} training charts of {len({r['song'] for r in tr})} songs", flush=True); prepare(tr); prepare(va)
    torch.manual_seed(0); m = net(); rng = np.random.default_rng(0); w = np.array([r["q"] for r in tr]); w = w / w.sum(); bits = BITS.to(dev); batch = int(os.environ.get("BATCH", 32))
    opt = torch.optim.AdamW(m.parameters(), lr=5e-4, weight_decay=0.05); sched = torch.optim.lr_scheduler.OneCycleLR(opt, 5e-4, total_steps=steps, pct_start=0.05)
    blank = np.zeros((0, fine_lib.S + 2 * fine_lib.M, 40), np.uint8); now = [0]
    def loss_of(rows, g, share, inside=False):                    # inside: count only the half bars of the human's own chart (whole-song rows: as the earlier networks were scored)
        if m.training and INSERT:
            dyn = []; rows = [with_insert(r, g, dyn) if g.random() < INSERT else r for r in rows]; fine_lib.dynamic(np.concatenate(dyn) if dyn else blank)
        a0 = [int(g.integers(0, max(len(r["tok"]) - CTX, 0) + 1)) if m.training else 0 for r in rows]
        hide = [np.ones(len(r["tok"]), bool) if LTR else g.random(len(r["tok"])) < s for r, s in zip(rows, share)]      # LTR: every half bar is guessed from those before it
        drop = np.stack([g.random(len(rows)) < 0.3, g.random(len(rows)) < 0.25, g.random(len(rows)) < 0.15, g.random(len(rows)) < 0.15], 1) if m.training else None      # as bars.train: the easier chart, the release, the style; and the beat finder's numbers
        x = pack_rows(rows, [r["tok"] if LTR else np.where(h, MASK, r["tok"]) for r, h in zip(rows, hide)], a0, drop); L = x[1].shape[1]
        if m.training and SELF and LTR and now[0] > int(os.environ.get("SELF_FROM", 1000)):           # own-writing practice: a draw for every half bar given the human's chart before it, then the chart is continued from a mix
            with torch.no_grad():                                 # drawn as it writes: no dropout (the Mac's fast attention refuses dropout without gradients)
                m.eval(); lg0 = run(m, x); m.train(); lg0[..., 0] = -1e9; draw = (lg0 - torch.log(-torch.log(torch.rand_like(lg0).clamp_min(1e-9)))).argmax(-1).cpu().numpy()
            mixed = []
            for i, (r, a) in enumerate(zip(rows, a0)):
                t = r["tok"].copy(); n = min(len(t) - a, L); t[a:a + n] = np.where(g.random(n) < SELF, draw[i, :n], t[a:a + n]); mixed.append(t)
            x = pack_rows(rows, mixed, a0, drop)
        tgt = np.zeros((len(rows), L), np.int64); hid = np.zeros((len(rows), L), np.float32)
        for i, (r, h, a) in enumerate(zip(rows, hide, a0)):
            n = min(len(r["tok"]) - a, L); tgt[i, :n] = r["tok"][a:a + n]; hid[i, :n] = h[a:a + n]
            if inside and "span" in r: hid[i, :n] *= (np.arange(a, a + n) >= r["span"][0]) & (np.arange(a, a + n) < r["span"][0] + r["span"][1])
        tgt, hid = torch.from_numpy(tgt).to(dev), torch.from_numpy(hid).to(dev)
        lg = run(m, x); ce = F.cross_entropy(lg.transpose(1, 2), tgt, reduction="none"); known = ((tgt > 0) & ~x[11]).float()
        z = m.feat.steps(m.feat.heard, x[7][:, None].expand_as(tgt))                # the second job: 0.5 x the summed loss of the 24 positions, as train_fine.py
        job = (F.binary_cross_entropy_with_logits(z, bits[tgt], reduction="none").sum(-1) * known).sum() / known.sum().clamp(min=1)
        return (ce * hid).sum() / hid.sum().clamp(min=1), job, ((lg.argmax(-1) == tgt).float() * hid).sum() / hid.sum().clamp(min=1)
    g7 = np.random.default_rng(7); dynv = []; va_ins = [with_insert(r, g7, dynv) for r in va[:192]] if INSERT else []; dynv = np.concatenate(dynv) if dynv else blank
    def first_choice(rows):                                        # the network's likeliest rhythm per half bar, the human's chart before it in view
        with torch.no_grad():
            return np.concatenate([run(m, pack_rows(rows[i:i + 64], [r["tok"] for r in rows[i:i + 64]], [0] * len(rows[i:i + 64]))).argmax(-1).cpu().numpy() for i in range(0, len(rows), 64)])
    def readout():
        """Where a human wrote nothing: how often the first choice is the empty half bar - outside the human's chart (intro,
        ending), inside a made stretch without music - and how often it is empty where the human stepped (a rest by mistake)."""
        c = np.zeros(10); top = first_choice(va)
        for k, r in enumerate(va):
            n = min(len(r["tok"]), CTX); t = r["tok"][:n]; e = top[k, :n] == EMPTY_TOK; j = np.arange(n)
            out_ = (j < r["span"][0]) | (j >= r["span"][0] + r["span"][1]) if "span" in r else np.zeros(n, bool); step = ~out_ & (t != EMPTY_TOK) & (t > 0)
            after = j >= r["span"][0] + r["span"][1] if "span" in r else np.zeros(n, bool)      # f15: the ending alone (after the human's last stepped half bar)
            c[:4] += [e[out_].sum(), out_.sum(), e[step].sum(), step.sum()]; c[6:8] += [e[after].sum(), after.sum()]
        if va_ins:
            fine_lib.dynamic(dynv); top = first_choice(va_ins)
            for k, r in enumerate(va_ins):
                n = min(len(r["tok"]), CTX); j = np.arange(n); ins = (j >= r["ins"][0]) & (j < r["ins"][0] + r["ins"][1]); hit = [(top[k, :n] == EMPTY_TOK)[ins].sum(), ins.sum()]
                c[4:6] += hit
                if r.get("noise"): c[8:10] += hit
        return (f"outside the human's chart left empty {100 * c[0] / max(c[1], 1):.1f}% | made stretches without music left empty {100 * c[4] / max(c[5], 1):.1f}% | the human's steps left empty by mistake {100 * c[2] / max(c[3], 1):.2f}%"
                f" | after the human's chart left empty {100 * c[6] / max(c[7], 1):.1f}%" + (f" | loud noise stretches left empty {100 * c[8] / max(c[9], 1):.1f}%" if c[9] else ""))
    best, run_l, t0 = 1e9, 0.0, time.time(); out = pathlib.Path("runs") / name; out.mkdir(exist_ok=True)
    for step in range(1, steps + 1):
        now[0] = step
        rows = [tr[i] for i in rng.choice(len(tr), batch, p=w)]; l, job, _ = loss_of(rows, rng, rng.uniform(0.05, 1.0, len(rows)))
        opt.zero_grad(set_to_none=True); (l + 0.5 * job).backward(); torch.nn.utils.clip_grad_norm_(m.parameters(), 1.0); opt.step(); sched.step()
        run_l = l.item() if step == 1 else 0.98 * run_l + 0.02 * l.item()
        if step % 500 == 0 or step == steps:
            m.eval(); res = {}
            with torch.no_grad():
                for s in (0.15, 0.5, 1.0):                         # few hidden (both neighbours in view) / half / everything (the sound alone)
                    g = np.random.default_rng(1); res[s] = np.mean([[z.item() for z in loss_of(va[i:i + 64], g, np.full(64, s), inside=True)] for i in range(0, len(va), 64)], 0)
                ro = " | " + readout() if "span" in va[0] else ""
            m.train(); v = float(res[0.5][0])
            print(f"step {step} train {run_l:.3f} | validation, hidden half bars guessed exactly: 15% hidden {100 * res[0.15][2]:.1f}%, half {100 * res[0.5][2]:.1f}% (choices {math.exp(v):.2f}), all {100 * res[1.0][2]:.1f}% | "
                  f"second job {res[0.5][1] / P:.3f} a position | {(time.time() - t0) / step:.2f} s/step" + ro, flush=True)
            if v < best:
                best = v; torch.save({"model": m.state_dict(), "step": step, "val": v, "lean": LEAN, "two": TWO, "level": _LEVELS()["ref"] if LEVEL else None, "self": SELF}, out / "best.pt")
    ck = torch.load(out / "best.pt", map_location="cpu", weights_only=False); m.load_state_dict(ck["model"]); m.eval()
    for r in va: r["feats"] = r["idx"][:, None, None]
    mine, theirs, n = fine_lib.hearing(m, va, dev)
    print(f"FINAL {name}: best round {ck['step']}. HEARING on {n} validation half bars - a position with a step ranked above one without (0.5 = chance): this network's listening layers {mine:.4f} | the timing network's opinion {theirs:.4f}", flush=True)


def decode(m, rows, way, seed, guide=1.5):
    """Whole charts, every half bar hidden at first. way = "once", or <order><passes> with order rand / conf / ltr and
    passes 0 = one half bar per pass. Each pass the network scores every hidden half bar, a rhythm is drawn for each (draw
    1.0), and a share of the draws is kept so that none is hidden after the last pass: an equal share per pass, chosen at
    random / where the drawn rhythm was likeliest / leftmost. The style counts `guide` times (as bars.rhythm_steps).
    A chart longer than the window is written window by window. -> a rhythm (number) per half bar, per chart."""
    order, passes = ("rand", 1) if way == "once" else (way.rstrip("0123456789"), int(way[len(way.rstrip("0123456789")):])); g = np.random.default_rng(seed)
    segs = [(i, a) for i, r in enumerate(rows) for a in range(0, len(r["tok"]), CTX)]; toks = [np.full(len(r["tok"]), MASK, np.int64) for r in rows]
    for b in range(0, len(segs), 64):
        sg = segs[b:b + 64]; rs = [rows[i] for i, _ in sg]; a0 = [a for _, a in sg]; n = [min(len(r["tok"]) - a, CTX) for r, a in zip(rs, a0)]; N = passes or max(n)
        for k in range(N):
            tk = [toks[i] for i, _ in sg]
            with torch.no_grad():
                told = run(m, pack_rows(rs, tk, a0)); plain = run(m, pack_rows(rs, tk, a0, code=[0] * len(rs)))
                lp = torch.log_softmax((plain + guide * (told - plain)).cpu().double().index_fill(2, torch.tensor([bars.OTHER]), -1e9), -1).numpy()   # never "a rhythm outside the stock"
            for j, ((i, a), nn_) in enumerate(zip(sg, n)):
                hid = np.flatnonzero(toks[i][a:a + nn_] == MASK)
                if not len(hid): continue
                draw = (lp[j, hid] + g.gumbel(size=(len(hid), V))).argmax(1); sure = lp[j, hid, draw]; take = int(math.ceil(len(hid) / (N - k)))
                keep = np.arange(len(hid)) if take >= len(hid) else g.permutation(len(hid))[:take] if order == "rand" else np.argsort(-sure)[:take] if order == "conf" else np.arange(take)
                toks[i][a + hid[keep]] = draw[keep]
    return [vp[t] for t in toks]


def evaluate(name, ways, n_songs, seeds, panel="val"):
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import GroupKFold
    fine_lib.use((panel,)); rows = pickle.load(open(f"{DATA}/{panel}.pkl", "rb")); prepare(rows)       # panel=valx: validation songs only the wider set has
    ok = lambda r: np.mean(np.asarray(r["pat"]) >= 0) > 0.9 and len(r["pat"]) >= 32                 # the songs and charts of free_run.py
    songs = sorted({r["song"] for r in rows}); good = [s for s in songs if all(ok(r) for r in rows if r["song"] == s)]; keep = good[::max(1, len(good) // n_songs)][:n_songs]
    R = [r for r in rows if r["song"] in set(keep)]; human = [np.asarray(r["pat"]) for r in R]; slot = np.array([r["slot"] for r in R]); group = np.array([r["song"] for r in R]); n = len(R); pop = bars.pop
    Dh = np.array([halfbar.describe48(halfbar.whole(h), 48) for h in human]); by = {}
    for r in R: by.setdefault(r["song"], []).append(r)
    todo = {s: sorted(by[s], key=lambda r: r["meter"]) for s in keep}
    def alike(Gs):                                              # half bars written exactly as the earlier half bar that SOUNDS most alike (the largest gap of 11-16), %
        num = den = 0
        for x, r, h in zip(Gs, R, human):
            t = r["twin"]; on = (t >= 0) & (h >= 0) & (h[np.maximum(t, 0)] >= 0); num += (x[on] == x[t[on]]).sum(); den += on.sum()
        return 100 * num / max(den, 1)
    print(f"{n} validation charts of {len(keep)} songs ({panel}); human charts: steps per bar {Dh[:, 5].mean():.2f}, bars filled by the 4 favourite rhythms {Dh[:, 8].mean():.1f}%, a bar the same as the one before {100 * Dh[:, 0].mean():.1f}%, a half bar the same as the one that sounds most alike {alike(human):.1f}%", flush=True)
    m = load(name); m.feat.tabulate(dev)
    by_level = level_styles() if CODE == "level" else None
    def chain(write, seed):                                     # as free_run.chain: one style per song, each level on the written easier chart
        out = {}; rng = np.random.default_rng(seed)
        for s in keep:
            code = int(rng.choice(bars.NSTYLE, p=st["share"])) + 1
            for r in by[s]: r["code"] = r.setdefault("own", r["code"]) if "code" in OWN else 0 if CODE == "none" else by_level(int(r["style"]), int(r["slot"]), int(r["meter"]), rng) if by_level else code       # OWN=code: the human chart's own style (a measurement, not a candidate)
        for depth in range(max(len(v) for v in todo.values())):
            batch = [todo[s][depth] for s in keep if len(todo[s]) > depth]; charts = []
            for r in batch:
                prev = todo[r["song"]][depth - 1] if depth else None
                charts.append(dict(r) if "below" in OWN else dict(r, below=np.zeros_like(r["below"]) if prev is None else bars.below_feats(out[id(prev)], prev["b0"], prev["meter"], len(r["pat"]), r["b0"], P)))   # OWN=below: the human's easier chart
            for r, w in zip(batch, write(charts, seed)): out[id(r)] = np.asarray(w, np.int64)
        return [out[id(r)] for r in R]
    for way in ways:
        if way.startswith("ar:"):                               # the check on this harness: a left-to-right network, written by bars.write_rhythms
            bars.CTX = 128; am, ack = bars.load_model(way[3:], dev); am.feat.tabulate(dev)
            write = lambda charts, seed: bars.write_rhythms(am, ack, [dict(c, guide=1.5, feats=c["idx"][:, None, None].repeat(P, 1)) for c in charts], dev, seed=seed)
        else:
            write = lambda charts, seed, way=way: decode(m, charts, way, seed)
        res = []; t0 = time.time()
        for seed in range(1, 1 + seeds):
            G = chain(write, seed); Dg = np.array([halfbar.describe48(halfbar.whole(x), 48) for x in G])
            agree = np.mean([2 * pop(h[h >= 0] & x[h >= 0]).sum() / max(pop(h[h >= 0]).sum() + pop(x[h >= 0]).sum(), 1) for h, x in zip(human, G)])
            exact = np.mean([np.mean(x[h >= 0] == h[h >= 0]) for h, x in zip(human, G)]); steps = np.median([pop(x[h >= 0]).sum() / max(pop(h[h >= 0]).sum(), 1) for h, x in zip(human, G)])
            X = np.concatenate([np.column_stack([Dh, slot]), np.column_stack([Dg, slot])]); y = np.r_[np.zeros(n), np.ones(n)]; p = np.zeros(2 * n)
            for a, b in GroupKFold(5).split(X, y, np.r_[group, group]):
                p[b] = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06, max_leaf_nodes=8, l2_regularization=1.0, random_state=0).fit(X[a], y[a]).predict_proba(X[b])[:, 1]
            res.append((agree, 100 * exact, steps, roc_auc_score(y, p), Dg[:, 5].mean(), Dg[:, 8].mean(), 100 * Dg[:, 0].mean(), alike(G)))
        q = np.mean(res, 0); sp = np.ptp(np.array(res), 0)
        print(f"  {way:10s} agree {q[0]:.3f} (seeds differ by {sp[0]:.3f}) | exact half bars {q[1]:.1f}% | steps per human step {q[2]:.2f} | judge {q[3]:.3f} ({sp[3]:.3f}) | steps per bar {q[4]:.2f}, favourites {q[5]:.1f}%, "
              f"same as the bar before {q[6]:.1f}%, as its sound-alike {q[7]:.1f}% | {(time.time() - t0) / seeds:.0f} s a seed", flush=True)


if __name__ == "__main__":
    opt = dict(a.split("=") for a in sys.argv[3:] if "=" in a); rest = [a for a in sys.argv[3:] if "=" not in a]
    if sys.argv[1] == "train": train(sys.argv[2], int(rest[0]) if rest else 6000)
    else: evaluate(sys.argv[2], rest, int(opt.get("songs", 120)), int(opt.get("seeds", 2)), opt.get("panel", "val"))
