"""The merged rhythm network's listening front (NOTEBOOK 11-17, "the merged rhythm network"). A bars network whose first
layer, instead of a linear layer on three numbers per position, looks each half bar's SOUND up in the store that
prep_fine.py wrote (data/bars24hf) and reads it with four small convolution layers: 32 learned numbers per position.
The half bar's number in the store travels where the three numbers did ("feats" [half bars, 24, 1]), so bars.train,
bars.inputs, bars.rhythm_steps and free_run.py are used as they are.
  use(splits)                 load the store(s), and make bars.build give this network whenever there is ONE input per position
  second_job(weight, rows)    training only: the listening layers also learn, from the sound and the level alone, on which of
                              the 24 positions the human chart steps (what the timing network learns, on the grid)
  hearing(model, rows, dev)   how well that second output ranks a half bar's positions, next to the timing network's opinion"""
import sys, pathlib, os
sys.path[:0] = ["src", "research/scratch"]
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F, bars
P = int(os.environ.get("GRID", 24))                              # positions a half bar: 24 (12 a beat), or 48 (24 a beat: 32nds and 48ths too; 11-18)
S, M, E, DATA = 96, 4, 32, "data/bars24hf" if P == 24 else "data/bars48w" if os.environ.get("WHOLE") else "data/bars48hf"      # WHOLE=1 (11-20): rows over the whole audio (prep_whole.py)
DYN = 8_000_000                                                  # numbers from here on: half bars made for one batch (fill.py's stretches without music), set by dynamic()
ST = S // P; KER, OFF, LEN = (4, M - 2, S) if ST == 4 else (3, M - 1, S + 1)    # the last layer: position k sits on slice M + ST k and reads OFF + ST k ..
STORE = []                                                       # (first number, uint8 [half bars, S + 2M, 40]) per split; number 0 = no half bar


def dynamic(arr):
    """This batch's made half bars [k, S + 2M, 40] uint8: numbers DYN, DYN + 1, ..."""
    STORE[:] = [e for e in STORE if e[0] != DYN] + [(DYN, arr)]


class Front(nn.Module):
    def __init__(self, extra, d):
        super().__init__()
        c = lambda i, o, dil=1: [nn.Conv1d(i, o, 5, padding=2 * dil, dilation=dil), nn.GELU()]
        self.conv = nn.Sequential(*c(40, 64), *c(64, 64), *c(64, 64, 2), nn.Conv1d(64, E, KER, stride=ST))    # 96 slices -> P positions
        self.lin = nn.Linear(2 * P * E + extra, d)
        self.level, self.where, self.step = nn.Embedding(26, E), nn.Embedding(P, E), nn.Sequential(nn.Linear(E, 64), nn.GELU(), nn.Linear(64, 1))    # the second job's head
        self.heard = self.meter = self.table = None; self.t0 = 1; self.levelled = False; self.beat_in = None

    def hear(self, idx, shift=None):
        """Store numbers [N] -> what the convolutions make of those half bars [N, P * E]."""
        if self.table is not None:                               # (a panel whose numbers do not start at 1: its table starts at t0)
            return self.table[idx] if self.t0 == 1 else self.table[torch.where(idx > 0, idx - self.t0 + 1, 0)]
        num = idx.cpu().numpy(); x = np.zeros((len(num), S + 2 * M, 40), np.uint8)
        for first, mel in STORE:
            m = (num >= first) & (num < first + len(mel)); x[m] = mel[num[m] - first]
        x = (torch.from_numpy(x).to(idx.device).float() * (12 / 255) - 6.0 - 2.1) / 2.0          # back to the stored units, then place.MEL_MEAN / MEL_STD
        if shift is not None: x = x + (shift / 2.0)[:, None, None]      # LEVEL (11-20): the song's sound moved to the common level, in the stored log units
        h = self.conv[:-1](x.transpose(1, 2))                    # position k sits on slice M + 4k: the last layer reads slices M - 2 + 4k .. M + 1 + 4k
        d = int(os.environ.get("SHIFT", 0))                       # a test: the sound read d slices late (+) or early (-) against the grid, |d| <= 2
        return self.conv[-1](h[:, :, OFF + d:OFF + d + LEN]).transpose(1, 2).reshape(len(num), P * E)

    def tabulate(self, dev):                                     # writing charts: every stored half bar is read once, not once per half bar written
        with torch.no_grad():
            n = sum(len(mel) for _, mel in STORE) + 1; lo = min(f for f, _ in STORE)
            if lo == 1:
                self.table = torch.cat([self.hear(torch.arange(a, min(a + 4096, n), device=dev)) for a in range(0, n, 4096)])
            else:                                                # row 0 = no half bar, then the stored ones from number lo on
                self.table = torch.cat([self.hear(torch.zeros(1, dtype=torch.long, device=dev))] + [self.hear(torch.arange(a, min(a + 4096, lo + n - 1), device=dev)) for a in range(lo, lo + n - 1, 4096)])
            self.t0 = lo

    def forward(self, feat):                                     # feat [B, L, 24 numbers of this half bar, 24 of the next, the easier chart]
        B, L = feat.shape[:2]; idx = torch.cat([feat[..., 0], feat[:, -1:, P]], 1).round().long()      # the half bars in view, and the one after the last
        shift = torch.cat([feat[..., 1], feat[:, -1:, 1]], 1).reshape(-1) if self.levelled else None      # the song's level shift rides in an unused slot (fill.pack_rows)
        self.beat_in = feat[..., 2:6]                              # and the beat finder's sureness in four more (fill.py BEAT)
        self.loud_in = feat[..., 6:7]                              # and the half bar's loudness against its song (fill.py LOUD)
        self.end_in = feat[..., 7:9]                               # and how near the end of the audio it is (fill.py END)
        h = self.hear(idx.reshape(-1), shift).reshape(B, L + 1, P * E); self.heard = h[:, :L].reshape(B, L, P, E)
        return self.lin(torch.cat([h[:, :L], h[:, 1:], feat[..., 2 * P:]], -1))

    def steps(self, heard, meter):                               # the second job: [.., P, E], the level [..] -> a score per position [.., P]
        # (told the level and WHICH position of the half bar it is - quarter, eighth, triplet line - as the timing network knows from its beat inputs)
        return self.step(heard + self.level(meter)[..., None, :] + self.where.weight).squeeze(-1)


_build = bars.build
def build(V, n_packs, P_=16, extra=0, d=256, layers=6, heads=4, drop=0.1, C=3):
    m = _build(V, n_packs, P_, extra, d, layers, heads, drop, C)
    if C != 1:
        return m
    m.feat = Front(extra, d); inner = m.forward
    def forward(feat, prev, ref, refsim, pos, phase, slot, meter, pack, fam, code):
        m.feat.meter = meter; return inner(feat, prev, ref, refsim, pos, phase, slot, meter, pack, fam, code)
    m.forward = forward; build.last = m
    return m


def use(splits=("val",)):
    first = 1; STORE.clear()
    for s in ("val", "train", "valx", "extra"):                  # numbered in this order (prep_fine.py; the last two: the wider set's own songs)
        if not pathlib.Path(f"{DATA}/{s}_mel.npy").exists(): continue
        mel = np.load(f"{DATA}/{s}_mel.npy", mmap_mode="r")
        if s in splits: STORE.append((first, mel))
        first += len(mel)
    bars.build, bars.SCALE = build, np.ones(1, np.float32)       # (the number is not scaled)


def bits_of(pat):
    return ((np.maximum(np.asarray(pat, np.int64), 0)[..., None] >> np.arange(P)) & 1).astype(np.float32)


def second_job(weight, rows):
    """bars.train scores a batch with F.cross_entropy(scores, the human's choices, reduction="none") and nothing else, so
    the second job is added there: per half bar, weight x the summed step / no-step loss of its 24 positions. Training
    mode only - validation, and with it the choice of the best round, stays the half-bar job alone. rows(): the training
    charts once bars.train has given them "tok" (a choice's steps are read off them, not worked out a second time)."""
    plain = F.cross_entropy; kept = {}
    def both(scores, target, **kw):
        ce = plain(scores, target, **kw); m = getattr(build, "last", None)
        if m is None or not m.training or kw.get("reduction") != "none":
            return ce
        if "bits" not in kept:
            V = scores.shape[1]; b = np.zeros((V, P), np.float32); known = np.zeros(V, np.float32)
            for r in rows():
                ok = np.asarray(r["pat"]) >= 0; b[r["tok"][ok]] = bits_of(r["pat"])[ok]; known[r["tok"][ok]] = 1
            b[bars.OTHER] = 0; known[bars.OTHER] = 0; kept["bits"], kept["known"] = torch.from_numpy(b).to(scores.device), torch.from_numpy(known).to(scores.device)
        y = kept["bits"][target]; z = m.feat.steps(m.feat.heard, m.feat.meter[:, None].expand_as(target))
        kept["last"] = (F.binary_cross_entropy_with_logits(z, y, reduction="none").sum(-1) * kept["known"][target])
        kept["n"] = kept.get("n", 0) + 1
        if kept["n"] in (1, 10, 30, 100) or kept["n"] % 500 == 0:   # how the second job is going, per position (0.693 = knows nothing; about 0.33 = "a tenth of positions have a step")
            print(f"  second job, training batch {kept['n']}: loss per position {(kept['last'].sum() / (P * kept['known'][target].sum())).item():.3f}", flush=True)
        return ce + weight * kept["last"]
    F.cross_entropy = both
    return kept


def rank_score(s, y):
    """Per half bar: how often a position with a step is scored above one without (ties half). s, y [N, P] -> mean over
    the half bars that have both kinds; 0.5 = chance, 1 = every step above every non-step."""
    out = []
    for a in range(0, len(s), 20000):
        s_, y_ = s[a:a + 20000], y[a:a + 20000] > 0.5; pair = y_[:, :, None] & ~y_[:, None, :]; d = s_[:, :, None] - s_[:, None, :]
        n = pair.sum((1, 2)); win = (((d > 0) + 0.5 * (d == 0)) * pair).sum((1, 2)); out.append((win / np.maximum(n, 1))[n > 0])
    return float(np.concatenate(out).mean())


def hearing(model, rows, dev):
    """On charts `rows` (data/bars24hf: "feats" = store numbers, "tn" = the timing network's opinion at the same
    positions): rank_score of the second job's output, of the timing network's opinion, and the half bars counted."""
    mine, theirs, ys = [], [], []
    with torch.no_grad():
        for r in rows:
            ok = np.asarray(r["pat"]) >= 0
            if not ok.any(): continue
            idx = torch.from_numpy(r["feats"][ok, 0, 0].astype(np.int64)).to(dev); h = model.feat.hear(idx).reshape(-1, P, E)
            mine.append(model.feat.steps(h, torch.full((len(idx),), int(r["meter"]), device=dev)).float().cpu().numpy())
            theirs.append(r["tn"][ok].astype(np.float32)); ys.append(bits_of(np.asarray(r["pat"])[ok]))
    mine, theirs, ys = map(np.concatenate, (mine, theirs, ys))
    return rank_score(mine, ys), rank_score(theirs, ys) if theirs.shape == ys.shape else float("nan"), len(ys)   # (the timing network's opinion exists on 24 positions only)


if __name__ == "__main__":                                       # self-check: rank_score; a choice's steps; the front's shapes and that position k reads slice M + 4k
    assert rank_score(np.array([[3.0, 1, 2, 0]]), np.array([[1.0, 0, 1, 0]])) == 1.0 and rank_score(np.array([[0.0, 1, 2, 3]]), np.array([[1.0, 0, 1, 0]])) == 0.25
    assert bits_of([5]).tolist()[0][:4] == [1, 0, 1, 0]
    torch.manual_seed(0); f = Front(27, 256); STORE.clear(); mel = np.zeros((2, S + 2 * M, 40), np.uint8); STORE.append((1, mel))
    base = f.hear(torch.tensor([1])).reshape(P, E)
    mel[0, M + ST * 7] = 255; hit = (f.hear(torch.tensor([1])).reshape(P, E) - base).abs().sum(1)      # a click on position 7's slice
    lit = np.flatnonzero(hit.detach().numpy() > 0); assert lit.min() + lit.max() == 14, hit      # the positions it reaches are centred on 7 (24: 5-9)
    feat = torch.zeros(3, 5, 2 * P + 27); feat[:, :, 0] = 1; feat[:, :, P] = 2
    assert f(feat).shape == (3, 5, 256) and f.heard.shape == (3, 5, P, E) and f.steps(f.heard, torch.zeros(3, 5, dtype=torch.long)).shape == (3, 5, P)
    STORE.clear(); mel2 = np.random.default_rng(0).integers(0, 255, (5, S + 2 * M, 40)).astype(np.uint8); STORE.append((1000, mel2)); f.eval()
    direct = f.hear(torch.tensor([0, 1000, 1004])); f.tabulate("cpu"); assert f.t0 == 1000 and torch.allclose(f.hear(torch.tensor([0, 1000, 1004])), direct, atol=1e-6)
    print("fine_lib: ok")
