"""The whole generator with its rhythm stage replaced by the fill-in network (NOTEBOOK 11-17, "the fill-in network in the
generator"). Runs a script (src/endtoend.py, ...) with generate.bar_rhythms swapped; src/ is not touched.
What the rhythm stage is then:
  - the song's spectrogram read on OUR tempo grid, 96 slices a half bar (as prep_fine.py stores it for training);
  - the fill-in network (fill.py; FILL=f2) settles every level's whole chart in passes (WAY=fade_4.5_16; fill2.py),
    easiest level first, each level shown the one written before it; the style counts once (GUIDE=1); the style is one
    per song by overall share, or with CODE=level one per chart, drawn for its family, difficulty and level;
  - kept from the generator: where a chart starts and ends (the timing network's sure moments at the hardest level), the
    note values a difficulty may use (Beginner quarters, Easy eighths), the "sounds most alike" pointer;
  - NOT there: the timing network's opinion per position and level, the sound-start filter, the loudness push, the
    density dial and its drafts, the stamina budget.
  python research/scratch/e2e_fill.py src/endtoend.py 62 test keep=true bars=b11s seed=0 ...   ("bars" only switches the bar path on)"""
import sys, os, runpy, zlib
sys.path[:0] = ["src", "research/scratch"]
import numpy as np, torch
ARGS, sys.argv = sys.argv[1:], ["fill2.py", os.environ.get("FILL", "f2")]
os.environ.setdefault("GUIDE", "1")
import fill2, fill, fine_lib, bars, generate
from generate import TICKS, FPS, GRID_STEP, STYLES
WAY = os.environ.get("WAY", "fade_4.5_16"); S, M, P = fine_lib.S, fine_lib.M, 24
NET = fill.load(sys.argv[2])
assert 0 in fill.vocab, "the stock has no empty half bar"
NOMASK = bool(os.environ.get("NOMASK"))                          # 11-17 g5: no note-value mask for Beginner / Easy
FAST = os.environ.get("FAST")                                    # 11-17 9 pm: WAY=write through fast_write.py (the song heard once per window, kept work); FAST=exact: its random numbers as fill2 draws them
if FAST:
    import fast_write
LEVEL = fill.level_styles() if fill.CODE == "level" else None      # CODE=level: each chart's style drawn from training charts of its family, difficulty and level


def fill_rhythms(meta, wanted, probs, grid, mel, events, style, honest, seed, title, pack, density=1.0, lead=None, alive=None, sure=None, later=None):
    code = int(meta.get("style_code") or np.random.default_rng([seed, zlib.crc32(title.encode())]).choice(len(fill.st["share"]), p=fill.st["share"]) + 1)
    T = len(events); out = []
    sure = np.flatnonzero(probs[max(lv for _, lv in wanted)] >= 0.5) if sure is None else sure
    if len(sure) < 8:
        return out, code
    first, last = int(sure[0]) - 4, int(sure[-1]) + 4               # as generate.bar_rhythms: no step before or after these moments
    b0 = max(int(np.floor(float(grid.beat_at(sure[0] / FPS)) / 4)), 0); nb = max(int(np.floor(float(grid.beat_at(sure[-1] / FPS)) / 4)), b0) + 1 - b0
    u0, nu = 2 * b0, 2 * nb; tick = 192 * b0 + 4 * np.arange(nu * P)
    fr = np.clip(np.round(grid.time_at(tick / TICKS) * FPS).astype(int), 0, T - 1)
    bits = lambda mk: (mk.reshape(nu, P).astype(np.int64) << np.arange(P)).sum(1)
    gb = 2.0 * u0 + np.arange(-M, nu * S + M) * (2.0 / S)           # the song on this grid, as prep_fine.py stores it: slices in beats -> frames
    f96 = np.clip(np.round(np.asarray(grid.time_at(gb), float) * FPS).astype(int), 0, T - 1)
    m40 = np.clip(np.round((np.asarray(mel, np.float32)[:T].reshape(T, 40, 2).mean(2) + 6.0) * (255 / 12.0)), 0, 255).astype(np.uint8)
    fine_lib.STORE[:] = [(1, m40[f96[np.arange(nu)[:, None] * S + np.arange(S + 2 * M)[None]]])]; NET.feat.table = None; NET.feat.tabulate(fill.dev)
    twin, alike = bars.sound_twins(mel, grid.time_at(2.0 * (u0 + np.arange(nu + 1))), u0); twin2, alike2 = fill.later_twin(twin, alike); prev = None
    for slot, level in sorted(wanted, key=lambda x: x[1]):
        if LEVEL and not meta.get("style_code"): code = LEVEL(STYLES[style], slot, level, np.random.default_rng([seed, zlib.crc32(title.encode()), level, 1]))
        ok = (fr >= first) & (fr <= last) & ((tick % int(GRID_STEP[slot] * TICKS) == 0) | (slot >= 2) | NOMASK)   # inside the chart; this difficulty's note values (NOMASK=1: any)
        r = dict(tok=np.zeros(nu, np.int64), idx=np.arange(1, nu + 1, dtype=np.float32), twin=twin, alike=alike, twin2=twin2, alike2=alike2, slot=slot, meter=level, pack=pack, style=STYLES[style], code=code, b0=u0,
                 allowed=bits(ok), below=np.zeros((nu, P + 3), np.float32) if prev is None else bars.below_feats(prev[0], u0, prev[1], nu, u0, P))
        s3 = [seed, zlib.crc32(title.encode()), level]
        pat = np.asarray(fast_write.decode(NET, r, s3, exact=FAST == "exact") if FAST and WAY == "write" else fill2.decode(NET, [r], WAY, s3)[0], np.int64); prev = (pat, level)
        ticks = tick[((pat[:, None] >> np.arange(P)) & 1).astype(bool).ravel()]
        if len(ticks) >= 8:
            out.append((slot, level, ticks, None))
    return out, code
    yield                                                           # (a generator, as bar_rhythms is: it asks the runner for nothing)


generate.bar_rhythms = fill_rhythms
print(f"e2e_fill: rhythm by the fill-in network {sys.argv[2]}, settled {WAY}, style x{fill2.GUIDE:g}", file=sys.stderr)
sys.argv = ARGS
runpy.run_path(sys.argv[0], run_name="__main__")
