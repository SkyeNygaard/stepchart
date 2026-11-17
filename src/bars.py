"""Rhythm one bar at a time, with a style code.

The step-by-step chooser (rhythm.py) writes stretches of near-identical bars; human charters switch often between a few
clearly different bar rhythms (README, Results 11). This model takes one decision per bar: which rhythm - one of the
stock of bar rhythms human charts use - given what the timing model thinks of each of the bar's positions, the rhythms
already chosen, the level, and a style code. A bar has P positions: 16 (sixteenth notes only; model b1) or 48 (every
sixteenth plus the triplet and swung positions between them; model b2). Style codes are groups of human charts that are put together alike
(how often a bar repeats, how much the step count jumps from bar to bar, how many different rhythms, how many rests):
told a chart's style in training, the model no longer has to average over every charter; at generation each song draws
one style and keeps it.

  python src/bars.py prep [device]      what the timing model thinks of every position of every bar of every chart -> data/bars48/
                                        (only the parts not yet on disk, so an interrupted run can simply be started again)
  python src/bars.py train --name b2 --grid 48 --styles-from b1     model -> runs/b2/ (styles taken from b1, so the codes keep their meaning)
  python src/bars.py train --name b1 --grid 16                      sixteenths only; fits its own styles
  python src/bars.py train --name b3 --grid 48 --styles-from b1 --link     also shown, bar by bar, what the song's next
                                        easier chart does: it learns from human chart sets how a harder level builds on
                                        an easier one (91.6% of the easier chart's steps reappear), instead of being
                                        rewarded by hand for keeping them
  python src/bars.py eval --name b2     validation charts: agreement, human-likeness and variety of the rhythms it writes
  python src/bars.py check              self-check of the grid helpers and of cached()
"""
import argparse, json, math, os, pathlib, pickle, sys, time
os.environ.setdefault("PYTORCH_MPS_HIGH_WATERMARK_RATIO", "0.7")
os.environ.setdefault("PYTORCH_MPS_LOW_WATERMARK_RATIO", "0.0")
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np

OTHER = 0                 # token for a bar whose rhythm is not in the stock (rare patterns; on the 16 grid also triplets and swung notes)
NSTYLE = 8                # number of style codes; code 0 means "not told"
CTX = 64                  # bars the model sees at once
POP = np.array([bin(i).count("1") for i in range(1 << 16)])
DATA = "data/bars48"      # prepared charts: feats [bars, 48, 3], feats16 [bars, 16, 3], pat (48-bit rhythm per bar, -1 = off even this grid)


def pop(x):
    """Number of steps in each rhythm (rhythms are numbers: bit k set = a step on position k; up to 48 positions)."""
    x = np.asarray(x, np.int64); return POP[x & 0xFFFF] + POP[(x >> 16) & 0xFFFF] + POP[(x >> 32) & 0xFFFF]


def to48(p, P):
    """A rhythm written on P positions per bar as one on 48 (-1 stays -1)."""
    p = np.asarray(p, np.int64)
    return p if P == 48 else np.where(p < 0, -1, sum(((np.maximum(p, 0) >> k) & 1) << (3 * k) for k in range(16)))


def to16(p):
    """A 48-position rhythm as a 16-position one, or -1 if it has a step between the sixteenths."""
    p = np.asarray(p, np.int64); q = np.maximum(p, 0)
    return np.where((p < 0) | (to48(sum(((q >> (3 * k)) & 1) << k for k in range(16)), 16) != q), -1, sum(((q >> (3 * k)) & 1) << k for k in range(16)))


def near(x, fr, reach=2):
    """For each position: the largest value of the per-frame curve x within `reach` frames (20 ms) of the position's frame
    fr - but never further than halfway to the neighbouring position: at 48 positions per bar and a fast tempo they are
    25 ms apart, and a sound on a sixteenth must not also light up the triplet position next to it."""
    fr = np.asarray(fr); gap = np.diff(fr); gap = np.minimum(np.r_[gap, 99], np.r_[99, gap])
    w = np.clip((gap - 1) // 2, 0, reach); out = np.asarray(x)[fr].astype(np.float32)
    for d in range(1, reach + 1):
        m = w >= d
        out[m] = np.maximum(out[m], np.maximum(x[np.clip(fr[m] - d, 0, len(x) - 1)], x[np.clip(fr[m] + d, 0, len(x) - 1)]))
    return out


def onset_z(mel, T):
    """The loudness-rise curve of the song in standard deviations, per 10 ms frame, T frames long."""
    from chart import onset_strength
    on = onset_strength(np.asarray(mel, np.float32)); z = (on - on.mean()) / (on.std() + 1e-6)
    return np.concatenate([z, np.zeros(max(T - len(z), 0), np.float32)])[:T].astype(np.float32)


def level_below(mel, T):
    """How far below the song's typical level the mix is, per 10 ms frame, in dB-like units (mean log-mel, 0.5 s smoothed,
    against its median; 0..30). The fourth input of a rhythm network with C = 4: onset_z is relative to the song, and in
    near-silence it is noise (Wesley's Theory: 12 steps over a quiet intro; human charts put 0 of 72,272 validation steps
    where the mix is 15 dB below the song's typical level)."""
    m = np.asarray(mel, np.float32).mean(1); lv = np.convolve(np.pad(m, 25, "edge"), np.ones(50, np.float32) / 50, "valid")[:len(m)] * (10 / np.log(10))
    d = np.clip(np.median(lv) - lv, 0, 30).astype(np.float32)
    return np.concatenate([d, np.zeros(max(T - len(d), 0), np.float32)])[:T]


SCALE = np.array([1 / 3, 1 / 2, 1, 1 / 10], np.float32)          # each input's scale on the way into the network (C = 3 uses the first three)


def position_feats(prob, z, fr, P, low=None):
    """What is known about each position [bars, P, 3]: the timing model's log-odds of a step, the loudness rise, and
    "something audibly starts here" (rise above 0.5); with low (level_below), a fourth: how far below the song's
    typical level the mix is there."""
    p = np.clip(near(prob, fr), 1e-4, 1 - 1e-4); zz = near(z, fr)
    f = [np.log(p / (1 - p)), np.clip(zz, -2, 6), zz > 0.5] + ([np.asarray(low)[np.asarray(fr)]] if low is not None else [])
    return np.stack(f, 1).reshape(-1, P, len(f)).astype(np.float16)


def bar_view(c, lag, prob, z, P=48, low=None):
    """One chart as bars. prob / z: per 10 ms frame, the timing model's probability and the loudness-rise curve.
    Returns (position_feats of the chart's bars, the human's rhythm per bar as a number - bit k set = a step on position
    k of P, -1 if the bar has a step off this grid -, first bar)."""
    T = len(prob); sb = c["beat"][c["is_step"]]; step = 192 // P
    b0, b1 = int(np.floor(sb.min() / 4 + 1e-6)), int(np.floor(sb.max() / 4 + 1e-6)) + 1
    gb = 4 * b0 + np.arange((b1 - b0) * P) * 4 / P
    spb = 60 / c["bpm_max"]; rb, rt = c["beat"], c["t"]
    t = np.interp(gb, rb, rt)
    t = np.where(gb < rb[0], rt[0] - (rb[0] - gb) * spb, np.where(gb > rb[-1], rt[-1] + (gb - rb[-1]) * spb, t))
    fr = np.clip(np.round(t * 100).astype(int) + lag, 0, T - 1)
    pat = np.zeros(b1 - b0, np.int64)
    for tk in np.round(sb * 48).astype(int):
        i = tk // 192 - b0
        pat[i] = -1 if (tk % step or pat[i] < 0) else pat[i] | (1 << ((tk % 192) // step))
    return position_feats(prob, z, fr, P, low), pat, b0


def prep(dev, splits=("val", "test", "train"), loud=False, dd_splits=()):
    """loud: feats with the fourth input (level_below). dd_splits: for the songs of these splits that have separated parts
    (data/hear/stems), every chart a second time with the drums turned all the way down (drumdrop.without) - timing model,
    loudness rise and level all from that version, the human chart unchanged as the answer; such rows carry dd=True."""
    import torch
    from place import index, usable, song_inputs, STYLES
    from place3 import load_model, predict3, condition, PACK_INDEX, meter_index
    from packs import FANMIX
    meta = json.load(open("runs/meta.json")); dev = torch.device(dev)
    model, ck = load_model(meta["placer"], dev); key = ck.get("level_key", "meter")
    out = pathlib.Path(DATA); out.mkdir(parents=True, exist_ok=True)
    S = [s for s in index() if usable(s) and s.get("q", 1) > 0 and s["pack"] not in FANMIX and pathlib.Path(f"data/beats/{s['id']}.npz").exists()]
    for split in splits:
        rows, t0 = [], time.time()
        for n, s in enumerate([s for s in S if s["split"] == split]):
            mel, beat = song_inputs(s); st = pathlib.Path(f"data/hear/stems/{s['id']}.npy")
            versions = [(np.asarray(mel, np.float32), False)]
            if split in dd_splits and st.exists():
                from drumdrop import without
                versions.append((without(mel, np.load(st, mmap_mode="r")), True))
            for m, dd in versions:
                z = onset_z(m, m.shape[0]); low = level_below(m, m.shape[0]) if loud else None
                for c in s["charts"]:
                    if c["slot"] > 4 or c["n_stops"] or c["is_step"].sum() < 16:
                        continue
                    pack, meter, _ = condition(s, c, "level", key)
                    prob = predict3(model, m, beat, c["slot"], STYLES[s["style"]], dev, pack, meter)
                    feats, pat, b0 = bar_view(c, s["lag"], prob, z, 48, low)
                    rows.append(dict(song=s["id"], slot=c["slot"], meter=meter, pack=pack, style=STYLES[s["style"]], gold=bool(s.get("gold")),
                                     q=float(s.get("q", 1.0)), feats=feats, feats16=bar_view(c, s["lag"], prob, z, 16, low)[0], pat=pat, b0=b0, dd=dd))
            if n % 200 == 0:
                print(split, n, "songs", len(rows), "charts", f"{time.time() - t0:.0f} s", flush=True)
        pickle.dump(rows, open(out / f"{split}.pkl", "wb"))
        print("wrote", split, len(rows), "charts", flush=True)


def by_slot(rows, V):
    """[V, 5]: how often human charts of each difficulty use each rhythm of the stock (rows carry "tok" and "slot")."""
    n = np.zeros((V, 5), np.int64)
    for r in rows:
        np.add.at(n[:, r["slot"]], r["tok"], 1)
    return n


def view(r, P):
    """A prepared chart as a model with P positions per bar sees it."""
    return r if P == 48 else dict(r, feats=r["feats16"], pat=to16(r["pat"]))


NAMES = ["bar same as the one before", "different rhythms per 100 bars", "change in steps from bar to bar", "same step count as the bar before",
         "empty bars", "steps per bar", "steps on odd sixteenths", "steps on off-beat eighths", "bars filled by the 4 favourite rhythms, %",
         "bars repeating a rhythm from 1, 2, 4 or 8 bars back, per 100", "next bar's step count alike (-1..1)", "steps between the sixteenths (triplets, swing), %"]
STYLE_DIMS = [0, 1, 2, 4, 5, 6, 7]      # the measures that define a style


def describe(pat, P=16):
    """How a chart is put together, from its bar rhythms (numbers on P positions per bar, -1 = a bar outside the grid): NAMES."""
    from collections import Counter
    st = P // 16; six = sum(1 << (k * st) for k in range(16)); odd = sum(1 << (k * st) for k in range(1, 16, 2)); off8 = sum(1 << (k * st) for k in range(2, 16, 4))
    pat = np.asarray(pat, np.int64); ok = pat >= 0; q = pat[ok]; n = pop(q)
    pair = ok[1:] & ok[:-1]; a, b = pat[:-1][pair], pat[1:][pair]; na, nb = pop(a), pop(b)
    busy = q[n >= 2]; cnt = Counter(busy.tolist())
    rep = sum(1 for i in range(len(pat)) if pat[i] >= 0 and n_at(pat[i]) >= 3 and any(i >= k and pat[i - k] == pat[i] for k in (1, 2, 4, 8)))
    like = float(np.corrcoef(na, nb)[0, 1]) if len(na) > 4 and na.std() > 0 and nb.std() > 0 else 0.0
    tot = max(n.sum(), 1)
    return np.array([np.mean(a == b) if len(a) else 0, 100 * len(cnt) / max(len(busy), 1), np.abs(na - nb).mean() if len(a) else 0,
                     np.mean(na == nb) if len(a) else 0, np.mean(q == 0) if len(q) else 0, n.mean() if len(n) else 0, pop(q & odd).sum() / tot,
                     pop(q & off8).sum() / tot, 100 * sum(sorted(cnt.values())[-4:]) / max(len(busy), 1), 100 * rep / max(len(pat), 1), like,
                     100 * pop(q & ~six).sum() / tot], np.float64)


n_at = lambda x: bin(int(x)).count("1")


def fit_styles(rows, P=16, seed=0):
    """Group the training charts into NSTYLE styles. Each measure is first put on the scale of its own difficulty, so a
    style is a way of charting, not a difficulty. Returns what is needed to give any chart its code."""
    from sklearn.cluster import KMeans
    D = np.array([describe(r["pat"], P)[STYLE_DIMS] for r in rows]); slot = np.array([r["slot"] for r in rows])
    mean = np.array([D[slot == k].mean(0) for k in range(5)]); std = np.array([D[slot == k].std(0) + 1e-6 for k in range(5)])
    km = KMeans(NSTYLE, n_init=5, random_state=seed).fit((D - mean[slot]) / std[slot])
    return {"mean": mean, "std": std, "centres": km.cluster_centers_, "share": np.bincount(km.labels_, minlength=NSTYLE) / len(rows)}


def style_code(pat, slot, st, P=16):
    """1..NSTYLE: the style whose centre this chart is closest to."""
    z = (describe(pat, P)[STYLE_DIMS] - st["mean"][slot]) / st["std"][slot]
    return int(np.argmin(((st["centres"] - z) ** 2).sum(1))) + 1


def below_feats(pat, b0, meter, n, first, P=48):
    """What a chart is shown of the next easier chart of its song, per bar [n, P + 3]: that chart's steps in the bar (pat:
    its rhythms, first bar b0; a bar it does not reach is empty), then "there is an easier chart", "its rhythm in this bar
    is known" (not off the grid) and its level / 20. n, first: the bars of the chart being written."""
    out = np.zeros((n, P + 3), np.float32); j = first + np.arange(n) - b0; pat = np.asarray(pat, np.int64)
    q = np.where((j >= 0) & (j < len(pat)), pat[np.clip(j, 0, len(pat) - 1)], 0)
    out[:, :P] = (np.maximum(q, 0)[:, None] >> np.arange(P)) & 1; out[:, P] = 1; out[:, P + 1] = q >= 0; out[:, P + 2] = meter / 20
    return out


def link(rows, P=48):
    """Give every prepared chart "below": below_feats of the chart of the same song with the nearest lower level (zeros if
    it is the song's easiest)."""
    songs = {}
    for r in rows:
        songs.setdefault(r["song"], []).append(r)
    for r in rows:
        lower = [o for o in songs[r["song"]] if o["meter"] < r["meter"]]
        o = max(lower, key=lambda o: o["meter"]) if lower else None
        r["below"] = np.zeros((len(r["pat"]), P + 3), np.float32) if o is None else below_feats(o["pat"], o["b0"], o["meter"], len(r["pat"]), r["b0"], P)


def twin_bars(feats):
    """For every bar: the earlier bar, at least two back, that the timing model and the loudness curve make look most
    like it (or -1), and how alike (-1..1)."""
    v = feats.reshape(len(feats), -1).astype(np.float32); v = (v - v.mean(0)) / (v.std(0) + 1e-6)
    v = v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9); sim = v @ v.T
    twin = np.full(len(v), -1); alike = np.zeros(len(v), np.float32)
    for i in range(2, len(v)):
        j = int(sim[i, :i - 1].argmax())
        if sim[i, j] >= 0.5:
            twin[i], alike[i] = j, sim[i, j]
    return twin, alike


def sound_twins(mel, edges, b0):
    """For every half bar: the same half of the earlier whole bar, two or more back, that SOUNDS most alike (80 bands x 8
    slices per half bar), and how alike (-1..1; no floor - the network is told the number). mel [frames of 10 ms, bands];
    edges: seconds of the half-bar lines (one more than there are half bars); b0: the first half bar's number (even = the
    first half of a bar). On human charts a half bar is exactly the one this names in 54% of cases at levels 10-13, over
    ALL half bars; the one twin_bars names (which exists for 58% of them) in 50%; this one's most-alike 58%: 65%
    (research/scratch/twin_pointer.py)."""
    n = len(edges) - 1; T = len(mel); fr = np.clip(np.round(np.asarray(edges) * 100).astype(int), 0, T - 1)
    half = np.array([np.asarray(mel[np.linspace(fr[u], max(fr[u + 1], fr[u] + 8) - 1, 8).astype(int).clip(0, T - 1)], np.float32).ravel() for u in range(n)])
    starts = [u for u in range(n - 1) if (b0 + u) % 2 == 0]; twin, alike = np.full(n, -1), np.zeros(n, np.float32)
    if len(starts) > 2:
        d = np.array([np.concatenate([half[u], half[u + 1]]) for u in starts]); d = d - d.mean(0); d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9; sim = d @ d.T
        for i in range(2, len(starts)):
            j = int(sim[i, :i - 1].argmax())
            for h in (0, 1):
                twin[starts[i] + h], alike[starts[i] + h] = starts[j] + h, sim[i, j]
    return twin, alike


def inputs(r, tok, V, a, b):
    """Model inputs for bars a..b-1 of chart r, given the tokens of all bars before each of them (tok)."""
    if "_f" in r:                                               # made once per chart by rhythm_steps
        f, nxt = r["_f"]
    else:
        f = r["feats"].astype(np.float32) * SCALE[:r["feats"].shape[-1]]
        nxt = np.concatenate([f[1:], np.zeros_like(f[:1])])
    if "twin" not in r:
        r["twin"], r["alike"] = twin_bars(r["feats"])
    tw = r["twin"][a:b]; has = tw >= 0
    more = [r["below"][a:b]] if r.get("below") is not None else []
    return (np.concatenate([f[a:b].reshape(b - a, -1), nxt[a:b].reshape(b - a, -1)] + more, 1),
            np.concatenate([[V if a == 0 else tok[a - 1]], tok[a:b - 1]]).astype(np.int64),
            np.where(has, tok[np.maximum(tw, 0)], V + 1).astype(np.int64), np.stack([r["alike"][a:b] * has, has], 1).astype(np.float32),
            np.minimum(np.arange(a, b), 255).astype(np.int64), ((r["b0"] + np.arange(a, b)) % 8).astype(np.int64))


def build(V, n_packs, P=16, extra=0, d=256, layers=6, heads=4, drop=0.1, C=3):
    import torch, torch.nn as nn

    class Bars(nn.Module):
        def __init__(self):
            super().__init__()
            self.feat, self.prev, self.ref, self.refsim = nn.Linear(2 * C * P + extra, d), nn.Embedding(V + 1, d), nn.Embedding(V + 2, d), nn.Linear(2, d)
            self.pos, self.phase = nn.Embedding(256, d), nn.Embedding(8, d)
            self.slot, self.meter, self.pack, self.fam, self.code = nn.Embedding(6, d), nn.Embedding(26, d), nn.Embedding(n_packs + 1, d), nn.Embedding(4, d), nn.Embedding(NSTYLE + 1, d)
            self.tf = nn.TransformerEncoder(nn.TransformerEncoderLayer(d, heads, 4 * d, drop, "gelu", batch_first=True, norm_first=True), layers)
            self.norm, self.out = nn.LayerNorm(d), nn.Linear(d, V)

        def forward(self, feat, prev, ref, refsim, pos, phase, slot, meter, pack, fam, code):
            x = self.feat(feat) + self.prev(prev) + self.ref(ref) + self.refsim(refsim) + self.pos(pos) + self.phase(phase)
            x = x + (self.slot(slot) + self.meter(meter) + self.pack(pack) + self.fam(fam) + self.code(code)).unsqueeze(1)
            L = x.shape[1]; mask = torch.triu(torch.full((L, L), float("-inf"), device=x.device), 1)
            return self.out(self.norm(self.tf(x, mask=mask)))
    return Bars()


def load_model(name, dev):
    import torch
    ck = torch.load(f"runs/{name}/best.pt", map_location="cpu", weights_only=False)
    ck["P"] = int(ck.get("P", 16))                                # positions per bar (b1 was saved before there was a choice)
    ck["extra"] = int(ck.get("extra", 0))                         # inputs per bar about the next easier chart (b3 on)
    model = build(len(ck["vocab"]), ck["n_packs"], ck["P"], ck["extra"], *ck.get("shape", (256, 6)), C=int(ck.get("C", 3))).to(dev).eval(); model.load_state_dict(ck["model"])
    return model, ck


def train(a):
    import torch, torch.nn.functional as F
    from place3 import PACK_INDEX
    dev = torch.device(a.device); out = pathlib.Path("runs") / a.name; out.mkdir(parents=True, exist_ok=True)
    P = a.grid
    tr, va = ([view(r, P) for r in pickle.load(open(f"{DATA}/{x}.pkl", "rb")) if not (getattr(a, "no_dd", False) and r.get("dd"))] for x in (a.train_on, "val"))
    if getattr(a, "channels", None):                              # a control on the same data: only the first `channels` inputs per position
        tr, va = ([dict(r, feats=r["feats"][..., :a.channels]) for r in x] for x in (tr, va))
    from collections import Counter
    cnt = Counter(int(x) for r in tr for x in r["pat"] if x >= 0)
    vocab = np.array([-1] + [k for k, v in cnt.most_common(4095 if P == 16 else 8191) if v >= 3], np.int64); V = len(vocab)      # token 0 = OTHER
    tok_of = {int(k): i for i, k in enumerate(vocab)}
    st = torch.load(f"runs/{a.styles_from}/best.pt", map_location="cpu", weights_only=False)["styles"] if a.styles_from else fit_styles(tr, P)
    if a.link:
        link(tr, P); link(va, P)
    if getattr(a, "more", None):                                  # further per-bar inputs, appended to "below" (experiments)
        a.more(tr, va, P)
    extra = tr[0]["below"].shape[1] if a.link else 0
    for r in tr + va:
        r["tok"] = np.array([tok_of.get(int(x), OTHER) if x >= 0 else OTHER for x in r["pat"]], np.int64); r["code"] = style_code(r["pat"], r["slot"], st, P)
    cover = np.mean([np.mean(r["tok"] > 0) for r in va])
    print(f"{len(tr)} training charts, {len(va)} validation charts; stock of {V - 1} bar rhythms covers {cover:.1%} of validation bars", flush=True)
    print("styles (share of charts; each measure in standard deviations from its difficulty's average):")
    for k in range(NSTYLE):
        print(f"  style {k + 1}: {st['share'][k]:5.1%}  " + "  ".join(f"{NAMES[j][:22]} {st['centres'][k][i]:+.1f}" for i, j in enumerate(STYLE_DIMS)), flush=True)
    shape = (getattr(a, "d", 256), getattr(a, "layers", 6)); ema = getattr(a, "ema", 0.0)      # experiments: width, depth, dropout, averaged weights
    C = int(tr[0]["feats"].shape[-1])                              # inputs per position: 3, or 4 with level_below
    model = build(V, len(PACK_INDEX), P, extra, *shape, drop=getattr(a, "drop", 0.1), C=C).to(dev)
    avg = None if not ema else {k: v.detach().clone() for k, v in model.state_dict().items()}
    rng = np.random.default_rng(0); w = np.array([r["q"] for r in tr]); w = w / w.sum()
    def batch(rows, train_mode):
        cols = [[] for _ in range(13)]
        for r in rows:
            n = len(r["tok"]); a0 = int(rng.integers(0, max(n - CTX, 0) + 1)) if train_mode else 0; b0 = min(a0 + CTX, n); m = b0 - a0
            if a.link and train_mode and rng.random() < 0.3:   # sometimes not shown the easier chart: it must also write a song's first level
                r = dict(r, below=np.concatenate([np.zeros_like(r["below"][:, :P + 3]), r["below"][:, P + 3:]], 1))
            x = inputs(r, r["tok"], V, a0, b0); pad = lambda z, v=0: np.concatenate([z, np.full((CTX - m,) + z.shape[1:], v, z.dtype)])
            told = not train_mode or rng.random() > 0.15
            vals = [pad(x[0]), pad(x[1]), pad(x[2], V + 1), pad(x[3]), pad(x[4]), pad(x[5]), r["slot"], r["meter"], r["pack"] if (not train_mode or rng.random() > 0.25) else 0,
                    r["style"], r["code"] if told else 0, pad(r["tok"][a0:b0]), pad(np.ones(m, np.float32))]
            for c_, v_ in zip(cols, vals):
                c_.append(v_)
        return [torch.from_numpy(np.stack(c_) if isinstance(c_[0], np.ndarray) else np.array(c_, np.int64)).to(dev) for c_ in cols]
    def loss_of(b):
        logit = model(*b[:11]); ce = F.cross_entropy(logit.transpose(1, 2), b[11], reduction="none")
        return (ce * b[12]).sum() / b[12].sum(), ((logit.argmax(-1) == b[11]).float() * b[12]).sum() / b[12].sum()
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=0.05); sched = torch.optim.lr_scheduler.OneCycleLR(opt, a.lr, total_steps=a.steps, pct_start=0.05)
    best, run, t0 = 1e9, 0.0, time.time()
    for step in range(1, a.steps + 1):
        l, _ = loss_of(batch([tr[i] for i in rng.choice(len(tr), a.batch, p=w)], True))
        opt.zero_grad(set_to_none=True); l.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0); opt.step(); sched.step()
        if avg is not None:                                       # a running average of the weights is what gets scored and saved
            with torch.no_grad():
                for k, v in model.state_dict().items():
                    avg[k].mul_(ema).add_(v.detach(), alpha=1 - ema) if v.dtype.is_floating_point else avg[k].copy_(v)
        run = l.item() if step == 1 else 0.98 * run + 0.02 * l.item()
        if step % 500 == 0 or step == a.steps:
            model.eval(); live = None
            if avg is not None:
                live = {k: v.detach().clone() for k, v in model.state_dict().items()}; model.load_state_dict(avg)
            with torch.no_grad():
                r = np.mean([[x.item() for x in loss_of(batch(va[i:i + 128], False))] for i in range(0, len(va), 128)], 0)
            print(f"step {step} train {run:.3f} | validation: choices per bar {math.exp(r[0]):.2f}, exact rhythm {r[1]:.1%} | {(time.time() - t0) / step:.2f} s/step", flush=True)
            if r[0] < best:
                best = r[0]
                torch.save({"model": model.state_dict(), "vocab": vocab, "styles": st, "n_packs": len(PACK_INDEX), "step": step, "val": r.tolist(), "P": P, "extra": extra, "shape": shape, "C": C}, out / "best.pt")
                np.savez(out / "stock.npz", vocab=vocab, share=st["share"], P=P, by_slot=by_slot(tr, V), extra=extra, C=C)     # what the generator needs besides the network: the stock of rhythms, how common each style is
            if live is not None:
                model.load_state_dict(live)
            model.train()


def run_parts(bits, g):
    """For every rhythm (bits [V, P]: a step on position k) and "two steps at most g positions apart are fast": position
    of its first and last step (-1 = none), the length in steps of the run of fast steps that starts on its first step,
    its longest run, the run that ends on its last step, and whether the bar is one single run."""
    V, P = bits.shape; some = bits.any(1)
    first = np.where(some, bits.argmax(1), -1); last = np.where(some, P - 1 - bits[:, ::-1].argmax(1), -1)
    lead, best, cur, prev, one = np.zeros(V, int), np.zeros(V, int), np.zeros(V, int), np.full(V, -99), np.ones(V, bool)
    for p in range(P):
        has = bits[:, p]; cont = has & (p - prev <= g)
        one &= ~(has & ~cont & (prev >= 0))                       # a second run starts
        cur = np.where(has, np.where(cont, cur + 1, 1), cur); best = np.maximum(best, cur)
        lead = np.where(has & one, cur, lead); prev = np.where(has, p, prev)
    return first, last, lead, best, np.where(some, cur, 0), one


BARS_IN = ("feat", "prev", "ref", "refsim", "pos", "phase", "slot", "meter", "pack", "fam", "code")     # the network's inputs, in order


def rhythm_steps(charts, vocab, temp=1.0, bonus=None, seed=0, resample=None):
    """Generator (nets.drive): draw a rhythm for every bar of several charts side by side, asking for the network once per
    bar with `yield "bars", inputs` and getting back the scores of every rhythm in the stock for the newest bar [charts, V].
    Numpy only. charts: dicts with feats [bars, P, 3], b0, slot, meter, pack, style, code, and optionally own [V] (which
    rhythms of the stock the chart may use at all), guide (how strongly the style code counts; 1 = as trained), allowed [bars]
    (masks: the positions the chart may use), keep [bars] with keep_weight (positions it is rewarded for using, per step) and
    budget = (g, longest run of fast steps allowed, steps allowed per `n` bars, n): a stamina limit read off human charts of
    the level - steps at most g positions apart count as fast (generate.bar_rhythms).
    (Tried and removed: never drawing the least likely rhythms, "top-p" - with the model alone the plain draw was the most
    human-like, judge 0.663 against 0.69-0.76 for five trimmed settings.) bonus [charts]: added to a rhythm's score per step it has (a dial for
    busier / sparser). Each chart draws from its own numpy generator, seeded from its "seed" if it has one, else from
    `seed` and its place in the list (copies of one chart with the same seed and different bonus differ only by the dial).
    resample = (every, fn): after every `every` choices fn(choices made, the charts' tokens so far) may return, per chart,
    which chart it carries on from - several drafts of one chart, the least human-looking dropped and the best copied
    (critic.referee). Charts that swap must be equally long.
    Returns one array of rhythms (numbers, bit k = position k) per chart."""
    V = len(vocab); vp = np.maximum(vocab, 0).astype(np.int64); steps = pop(vp).astype(np.float32)
    P = charts[0]["feats"].shape[1] if charts else 16; six = sum(1 << (k * (P // 16)) for k in range(16))     # the sixteenth-note positions
    on16, off16 = pop(vp & six).astype(np.float64), pop(vp & ~six).astype(np.float64)
    n = [len(c["feats"]) for c in charts]; toks = [np.zeros(k, np.int64) for k in n]; toks_steps = [np.zeros(k, np.int64) for k in n]
    gens = [np.random.default_rng(c["seed"] if "seed" in c else np.r_[np.atleast_1d(seed), i]) for i, c in enumerate(charts)]
    bonus = np.zeros(len(charts), np.float32) if bonus is None else np.asarray(bonus, np.float32)
    bits = ((vp[:, None] >> np.arange(P)) & 1).astype(bool); parts = {}          # run_parts per "fast" gap, worked out once
    tail = np.zeros(len(charts), int); lastpos = np.full(len(charts), -99)        # the fast run each chart is in, and where its last step was
    for c in charts:                                            # inputs() made these again for every bar written: a third of this
        f = c["feats"].astype(np.float32) * SCALE[:c["feats"].shape[-1]]    # function's time, and more in a browser
        c["_f"] = (f, np.concatenate([f[1:], np.zeros_like(f[:1])]))
    # Equally long charts with no drafts swapped (every song made by generate.py): the inputs of ALL bars are laid out once,
    # the rows doubled if the style code is turned up, and each request is a view of the bars in sight; only "the choice
    # before" and "the choice of the bar it sounds like" are filled in as bars are written. (Before, every request built
    # each chart's window again and doubled it: half of this function's time, more in a browser.)
    whole = None
    if charts and len(set(n)) == 1 and resample is None:
        C = len(charts); one = [inputs(c, toks[j], V, 0, n[0]) for j, c in enumerate(charts)]
        whole = {k: np.stack([x_[q] for x_ in one]) for q, k in enumerate(BARS_IN[:6])}
        whole.update({k: np.array([c[key] for c in charts], np.int64) for k, key in zip(BARS_IN[6:], ("slot", "meter", "pack", "style", "code"))})
        if any(c.get("guide", 1.0) != 1 for c in charts):
            whole = {k: np.concatenate([v, np.zeros_like(v) if k == "code" else v]) for k, v in whole.items()}
        twin = np.stack([c["twin"] for c in charts]); rows = np.arange(C); T = np.stack(toks); toks = list(T)      # (toks[j] are rows of T from here on)
    for i in range(max(n, default=0)):
        act = [j for j in range(len(charts)) if n[j] > i]; a = max(0, i + 1 - charts[0].get("ctx", CTX))     # (half-bar models look back twice as many choices)
        g = np.array([charts[j].get("guide", 1.0) for j in act], np.float32)
        if whole is not None:
            for r0 in range(0, len(whole["prev"]), C):          # (once, or twice when the rows are doubled)
                whole["prev"][r0:r0 + C, i] = T[:, i - 1] if i else V
                whole["ref"][r0:r0 + C, i] = np.where(twin[:, i] >= 0, T[rows, np.maximum(twin[:, i], 0)], V + 1)
            out = (yield "bars", {k: v[:, a:i + 1] if k in BARS_IN[:6] else v for k, v in whole.items()})[0]
            logit = out if len(out) == C else (lambda lg, plain: plain + g[:, None] * (lg - plain))(*np.split(out, 2))
        else:
            xs = [inputs(charts[j], toks[j], V, a, i + 1) for j in act]
            x = {k: np.stack([x_[q] for x_ in xs]) for q, k in enumerate(BARS_IN[:6])}
            x.update({k: np.array([charts[j][c] for j in act], np.int64) for k, c in zip(BARS_IN[6:], ("slot", "meter", "pack", "style", "code"))})
            if (g != 1).any():      # the style code turned up (or down): go g times as far as the code moves the scores from "no style told"
                logit, plain = np.split((yield "bars", {k: np.concatenate([v, np.zeros_like(v) if k == "code" else v]) for k, v in x.items()})[0], 2)   # (both in one call)
                logit = plain + g[:, None] * (logit - plain)
            else:
                logit = (yield "bars", x)[0]
        logit = logit / temp + bonus[act][:, None] * steps[None]
        for r, j in enumerate(act):
            lg = logit[r].astype(np.float64); lg[OTHER] = -1e9
            if charts[j].get("own") is not None:
                lg[~charts[j]["own"]] = -1e9
            if charts[j].get("allowed") is not None:
                lg[(vp & ~int(charts[j]["allowed"][i])) != 0] = -1e9
            if charts[j].get("keep") is not None:               # steps it is rewarded for containing (those of the level below)
                kept = pop(vp & int(charts[j]["keep"][i])).astype(np.float64)
                if charts[j].get("keep_fair"):                  # ... counted beyond what a bar with that many steps keeps by chance: a bar full of
                    k = int(charts[j]["keep"][i])               # sixteenths "keeps" everything, and the plain count made hard charts run on
                    kept -= on16 * bin(k & six).count("1") / 16 + off16 * bin(k & ~six).count("1") / 32
                lg += charts[j].get("keep_weight", 0.5) * kept
            if charts[j].get("budget") is not None:             # no fast run longer, and no stretch busier, than human charts of the level have
                g, run_cap, per_cap, nbar = charts[j]["budget"]
                if g not in parts:
                    parts[g] = run_parts(bits, g)
                first, last, lead, best, end, one = parts[g]
                joins = (first >= 0) & (first - lastpos[j] <= g)
                over = (np.maximum(best, np.where(joins, tail[j] + lead, 0)) > run_cap) | (steps + pop(toks_steps[j][max(i - nbar + 1, 0):i]).sum() > per_cap)
                if (lg[~over] > -1e8).any():                    # (if nothing else is left, the limit gives way)
                    lg[over] = -1e9
            if charts[j].get("like") is not None:               # further positions it is rewarded for (e.g. where a followed instrument starts a sound)
                lg += charts[j].get("like_weight", 0.7) * pop(vp & int(charts[j]["like"][i]))
            e = np.exp(lg - lg.max()); toks[j][i] = gens[j].choice(V, p=e / e.sum()); toks_steps[j][i] = vp[toks[j][i]]
            if charts[j].get("budget") is not None:
                k = toks[j][i]; first, last, lead, best, end, one = parts[charts[j]["budget"][0]]
                if first[k] < 0:
                    lastpos[j] -= P
                else:
                    tail[j] = tail[j] + end[k] if (first[k] - lastpos[j] <= charts[j]["budget"][0] and one[k]) else end[k]; lastpos[j] = last[k] - P
        if resample is not None and (i + 1) % resample[0] == 0 and i + 1 < max(n):
            src = resample[1](i + 1, toks)
            if src is not None:
                old = [t.copy() for t in toks], [t.copy() for t in toks_steps], tail.copy(), lastpos.copy()
                for j, k in enumerate(src):
                    if k != j and n[j] > i + 1:
                        toks[j][:i + 1], toks_steps[j][:i + 1], tail[j], lastpos[j] = old[0][k][:i + 1], old[1][k][:i + 1], old[2][k], old[3][k]
    return [vp[t] for t in toks]


def write_rhythms(model, ck, charts, dev, temp=1.0, bonus=None, seed=0, resample=None):
    """rhythm_steps with the PyTorch model on this computer."""
    import torch
    from nets import drive
    def run(name, x):
        with torch.no_grad():
            return [model(*(torch.from_numpy(x[k]).to(dev) for k in BARS_IN))[:, -1].float().cpu().numpy()]
    return drive(rhythm_steps(charts, ck["vocab"], temp, bonus, seed, resample), run)


def cached(model):
    """run(x) -> the scores for the newest bar [rows, V], as model(...)[:, -1] gives them - but only the newest bar goes
    through the network. The model looks backwards only, so what each layer made of the earlier bars does not change
    from one call to the next; it is kept (per layer, the "keys" and "values" the newest bar looks back at). The full
    pass re-reads up to 128 half-bars for every half-bar written: 45 of the 62 s a 4-minute song took; this is about
    2 ms a call on the CPU against 12 (so give it a model on the CPU: the calls are too small for a GPU to pay).
    rhythm_steps sends the whole window every time, so nothing has to be told: if the rows are those of the call
    before with one bar added, the kept work is used; if not (new charts, drafts swapped), it is made again.
    One difference from the full pass: when the window is full and slides, the full pass re-reads all of it; this
    starts again from its newer half, so a bar looks back between half a window and a whole one."""
    import torch, torch.nn.functional as F
    from nets import unread, step_through, BARS_SEQ
    st, kv = {}, [None] * len(model.tf.layers)

    def run(x):
        lo, n = unread(st, x, BARS_SEQ, True)
        if not n:
            kv[:] = [None] * len(kv)
        t = {k: torch.from_numpy(np.ascontiguousarray(x[k][:, lo:] if k in BARS_SEQ else x[k])) for k in BARS_IN}
        with torch.no_grad():
            h = model.feat(t["feat"]) + model.prev(t["prev"]) + model.ref(t["ref"]) + model.refsim(t["refsim"]) + model.pos(t["pos"]) + model.phase(t["phase"])
            h = h + (model.slot(t["slot"]) + model.meter(t["meter"]) + model.pack(t["pack"]) + model.fam(t["fam"]) + model.code(t["code"])).unsqueeze(1)
            out = model.out(model.norm(step_through(model.tf.layers, h, kv, n)[:, -1]))
        return [out.float().numpy()]
    return run


def evaluate(a):
    import torch
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import GroupKFold
    dev = torch.device(a.device); model, ck = load_model(a.name, dev); st, P = ck["styles"], ck["P"]
    # everything is compared on the 48-position grid, whatever grid the model writes on: a human triplet the model cannot write counts as missed
    va = [r for r in pickle.load(open(f"{DATA}/{a.split}.pkl", "rb")) if np.mean(r["pat"] >= 0) > 0.9 and len(r["pat"]) >= 16][: a.limit]
    mine = [view(r, P) for r in va]
    if ck["extra"]:
        link(mine, P)
    for r in mine:
        r["code"] = style_code(r["pat"], r["slot"], st, P)
    rng = np.random.default_rng(0); song_code = {}
    drawn = [song_code.setdefault(r["song"], int(rng.choice(NSTYLE, p=st["share"])) + 1) for r in va]
    human = [r["pat"] for r in va]; group = np.array([r["song"] for r in va]); slot = np.array([r["slot"] for r in va])
    # the consensus: every sixteenth the timing model rates above a bar, the bar set per difficulty so that as many steps
    # come out as the human charts have
    cons = [None] * len(va)
    for k in range(5):
        ids = [i for i, r in enumerate(va) if r["slot"] == k]
        if ids:
            lg = np.concatenate([va[i]["feats16"][..., 0].ravel() for i in ids]); want = sum(pop(np.maximum(human[i], 0)).sum() for i in ids)
            thr = np.sort(lg)[::-1][min(int(want), len(lg) - 1)]
            for i in ids:
                cons[i] = to48(((va[i]["feats16"][..., 0] > thr) * (1 << np.arange(16))).sum(1).astype(np.int64), 16)
    variants = {"consensus of the timing model": cons}
    for label, codes in (("bar model, told the human chart's style", [r["code"] for r in mine]), ("bar model, style drawn per song", drawn), ("bar model, no style told", [0] * len(va))):
        variants[label] = [to48(g, P) for g in write_rhythms(model, ck, [dict(r, code=c) for r, c in zip(mine, codes)], dev, temp=a.temp, seed=1)]
    Dh = np.array([describe(h, 48) for h in human]); six = sum(1 << (3 * k) for k in range(16))
    def agree(h, g):
        ok = h >= 0; tp = pop(h[ok] & g[ok]).sum(); return 2 * tp / max(pop(h[ok]).sum() + pop(g[ok]).sum(), 1)
    def judge(Dg):
        X = np.concatenate([np.column_stack([Dh, slot]), np.column_stack([Dg, slot])]); y = np.r_[np.zeros(len(Dh)), np.ones(len(Dg))]; g2 = np.r_[group, group]; p = np.zeros(len(y))
        for tr, te in GroupKFold(5).split(X, y, g2):
            p[te] = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06, max_leaf_nodes=8, l2_regularization=1.0, random_state=0).fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
        return roc_auc_score(y, p)
    def between(G):       # steps between the sixteenths: the human's, the written ones, and those both have
        t = [(pop(h[h >= 0] & ~six).sum(), pop(g[h >= 0] & ~six).sum(), pop(h[h >= 0] & g[h >= 0] & ~six).sum()) for h, g in zip(human, G)]
        return np.sum(t, 0)
    show = [2, 3, 10, 1, 9, 8, 5, 11]
    print(f"model {a.name} ({P} positions per bar, stock of {len(ck['vocab']) - 1} rhythms): {len(va)} {a.split} charts ({len(set(group))} songs), rhythm only, on the human chart's own bar lines")
    print(f"{'':42s} agree  judge | " + " | ".join(NAMES[j][:24] for j in show) + " | spread across charts of: bar-to-bar change, different rhythms | steps between the sixteenths: human's, written, shared")
    print(f"{'human charts':42s}   -      -   | " + " | ".join(f"{Dh[:, j].mean():24.2f}" for j in show) + f" | {Dh[:, 2].std():.2f}, {Dh[:, 1].std():.1f}")
    for label, G in variants.items():
        Dg = np.array([describe(g, 48) for g in G])
        print(f"{label:42s} {np.mean([agree(h, g) for h, g in zip(human, G)]):.3f}  {judge(Dg):.3f} | " + " | ".join(f"{Dg[:, j].mean():24.2f}" for j in show)
              + f" | {Dg[:, 2].std():.2f}, {Dg[:, 1].std():.1f} | " + ", ".join(str(int(x)) for x in between(G)), flush=True)
    for name, ids in (("charts where the human uses triplets or swing in 5%+ of steps", [i for i in range(len(va)) if Dh[i, 11] >= 5]), ("all other charts", [i for i in range(len(va)) if Dh[i, 11] < 5])):
        if ids:
            print(f"  {name} ({len(ids)}): agreement " + "; ".join(f"{label.split(',')[-1].strip()} {np.mean([agree(human[i], G[i]) for i in ids]):.3f}" for label, G in variants.items()), flush=True)
    straight = [i for i in range(len(va)) if Dh[i, 11] == 0]; G = variants["bar model, style drawn per song"]; Dg = np.array([describe(G[i], 48) for i in straight])
    print(f"  on the {len(straight)} charts where the human has no step between the sixteenths, the model (style drawn) puts {Dg[:, 11].mean():.2f}% of its steps there; "
          f"{np.mean(Dg[:, 11] > 0):.0%} of those charts get at least one, {np.mean(Dg[:, 11] >= 2):.0%} get 2% or more", flush=True)
    if a.temp != 1.0:
        return
    # does the style code steer? every chart written in each style in turn
    some = mine[:: max(len(mine) // 80, 1)][:80]
    print("the same charts written in each style (bar-to-bar change | different rhythms per 100 bars | bar same as the one before | steps per bar):")
    for k in range(1, NSTYLE + 1):
        D = np.array([describe(to48(g, P), 48) for g in write_rhythms(model, ck, [dict(r, code=k) for r in some], dev, seed=2)])
        print(f"  style {k}: {D[:, 2].mean():.2f} | {D[:, 1].mean():5.1f} | {D[:, 0].mean():.2f} | {D[:, 5].mean():.2f}", flush=True)


def check():
    """Self-check of the grid helpers."""
    assert pop([0, 1, (1 << 47) | 5]).tolist() == [0, 1, 3]
    m_ = np.random.default_rng(0).normal(size=(1600, 80)).astype(np.float32); m_[1200:1600] = m_[400:800]      # bars 6-7 sound exactly like bars 2-3
    tw_, al_ = sound_twins(m_, np.arange(17) * 1.0, 4)
    assert tw_[12:16].tolist() == [4, 5, 6, 7] and al_[12] > 0.99 and tw_[:4].tolist() == [-1] * 4
    p16 = np.array([0b1000100010001, 0xFFFF, -1]); assert to16(to48(p16, 16)).tolist() == p16.tolist() and to48(p16, 16)[0] == 1 | 1 << 12 | 1 << 24 | 1 << 36
    assert to16([1 << 4, 1 << 3]).tolist() == [-1, 2]                                      # a triplet position has no sixteenth
    x = np.zeros(100, np.float32); x[50] = 1                                              # a sound on frame 50 ...
    assert near(x, np.array([40, 48, 56])).tolist() == [0, 1, 0] and near(x, np.array([47, 49, 51, 53])).tolist() == [0, 0, 0, 0] and near(x, np.array([48, 50, 52])).tolist() == [0, 1, 0]
    c = dict(beat=np.arange(0, 8, 1 / 12), t=np.arange(0, 8, 1 / 12) * 0.5, is_step=np.isin(np.arange(96), [0, 4, 8, 12, 51]), bpm_max=120.0)
    f, pat, b0 = bar_view(c, 0, np.full(500, 0.5, np.float32), np.zeros(500, np.float32), 48)   # steps on beats 0, 1/3, 2/3, 1 and 4.25
    assert f.shape == (2, 48, 3) and b0 == 0 and pat.tolist() == [1 | 1 << 4 | 1 << 8 | 1 << 12, 1 << 3] and bar_view(c, 0, np.full(500, 0.5, np.float32), np.zeros(500, np.float32), 16)[1].tolist() == [-1, 2]
    d = describe(pat, 48); assert abs(d[11] - 40) < 1e-6 and d[5] == 2.5                  # 2 of 5 steps sit between the sixteenths
    rows = [dict(song="s", meter=3, b0=1, pat=np.array([1, 5])), dict(song="s", meter=7, b0=0, pat=np.array([3, 3, -1, 3])), dict(song="s", meter=9, b0=2, pat=np.array([7]))]; link(rows)
    assert not rows[0]["below"].any() and rows[1]["below"][:, :3].tolist() == [[0, 0, 0], [1, 0, 0], [1, 0, 1], [0, 0, 0]] and rows[1]["below"][0, 48:].tolist() == [1, 1, 0.15000000596046448]
    assert rows[2]["below"][0, 49] == 0 and rows[2]["below"][0, 50] == np.float32(0.35)        # the level-7 chart's bar 2 is off the grid: shown as unknown
    b = np.zeros((3, 16), bool); b[0, [0, 1, 2, 8]] = True; b[1, :] = True                  # three sixteenths then a lone step; a full bar; an empty bar
    first, last, lead, best, end, one = run_parts(b, 1)
    assert first.tolist() == [0, 0, -1] and last.tolist() == [8, 15, -1] and lead.tolist() == [3, 16, 0] and best.tolist() == [3, 16, 0] and end.tolist() == [1, 16, 0] and one.tolist() == [False, True, True]
    import torch                                                                           # cached(): the same scores as the full pass while the window grows
    torch.manual_seed(0); V, B, N = 20, 3, 12; net = build(V, 2, 16, 0, 32, 2).eval(); rng = np.random.default_rng(0); run = cached(net)
    X = dict(feat=rng.normal(size=(B, N, 96)).astype(np.float32), prev=rng.integers(0, V, (B, N)), ref=rng.integers(0, V + 2, (B, N)), refsim=rng.random((B, N, 2)).astype(np.float32),
             pos=np.tile(np.arange(N), (B, 1)), phase=np.tile(np.arange(N) % 8, (B, 1)), slot=rng.integers(0, 5, B), meter=rng.integers(1, 20, B), pack=rng.integers(0, 2, B), fam=rng.integers(0, 4, B), code=rng.integers(0, 9, B))
    for i in range(N):
        x = {k: v if v.ndim == 1 else v[:, :i + 1] for k, v in X.items()}
        assert np.abs(run(x)[0] - net(*(torch.from_numpy(x[k]) for k in BARS_IN))[:, -1].detach().numpy()).max() < 1e-4
    assert run(x)[0].shape == (B, V)                                                       # a window that did not grow is made afresh, from its newer half
    # rhythm_steps: requests from arrays made once (the usual path) against windows built again at every bar (the path taken
    # when drafts may be swapped): the same numbers in every request, so the same rhythms
    def told(swap):
        seen = []; r0 = np.random.default_rng(7); fe = (np.tile(r0.normal(size=(8, 16, 3)), (5, 1, 1)) + 0.05 * r0.normal(size=(40, 16, 3))).astype(np.float16)   # bars that come back: every bar from the 8th on sounds like an earlier one
        ch = [dict(feats=fe, b0=1, slot=2, meter=8 + k, pack=0, style=0, code=2, seed=[5, k], guide=1.5, ctx=12) for k in range(3)]; assert (twin_bars(fe)[0][10:] >= 0).all()
        def answer(name, x):
            seen.append({k: np.array(v) for k, v in x.items()}); r = np.random.default_rng(len(seen)); return [r.normal(size=(len(x["slot"]), 5)).astype(np.float32)]
        from nets import drive
        return drive(rhythm_steps(ch, np.array([-1, 1, 3, 5, 15]), resample=(10 ** 9, None) if swap else None), answer), seen
    (pa, sa), (pb, sb) = told(False), told(True)
    assert len(sa) == len(sb) == 40 and all(np.array_equal(p, q) for p, q in zip(pa, pb)) and all(set(u) == set(v) and all(np.array_equal(u[k], v[k]) and u[k].dtype == v[k].dtype for k in u) for u, v in zip(sa, sb))
    print("bars.py self-check passed")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["prep", "train", "eval", "check"]); ap.add_argument("device", nargs="?", default="mps")
    ap.add_argument("--name", default="b2"); ap.add_argument("--steps", type=int, default=8000); ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--lr", type=float, default=5e-4); ap.add_argument("--split", default="val"); ap.add_argument("--limit", type=int, default=10 ** 9); ap.add_argument("--train-on", default="train")
    ap.add_argument("--temp", type=float, default=1.0, help="eval: below 1 the model keeps closer to the rhythms it finds most likely")
    ap.add_argument("--grid", type=int, default=48, choices=[16, 48], help="positions per bar the model writes on"); ap.add_argument("--styles-from", help="take the style groups from this model instead of fitting them")
    ap.add_argument("--link", action="store_true", help="train: also show the model what the song's next easier chart does in each bar")
    a = ap.parse_args()
    {"prep": lambda: prep(a.device, [x for x in ("val", "test", "train") if not pathlib.Path(f"{DATA}/{x}.pkl").exists()]), "train": lambda: train(a), "eval": lambda: evaluate(a), "check": check}[a.cmd]()
