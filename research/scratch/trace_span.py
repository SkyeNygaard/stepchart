"""Where do the steps of a stretch go? One full song through the generator as the site runs it; inside <from>-<to> seconds
and, for comparison, the same length just before it, per level:
  expects   steps the timing network alone expects (its probabilities summed)
  peaks     moments it is at least half sure of (0.25+), and how many of them lie within 20 ms of a grid position
  seen      grid positions whose reading of the timing network (what the rhythm network is shown; after the loudness push)
            is 0.5+ / 0.25+, and positions where a sound audibly starts
  allowed   positions the rhythm network may use
  drafts    steps in each draft the rhythm network wrote (asked level-1, level, +1, +3), and in the one kept
  python research/scratch/trace_span.py <device> <audio> <from s> <to s> <rhythm model> [key=value ...]"""
import sys, json, numpy as np, torch
sys.path.insert(0, "src")
from prep import decode, logmel
from nets import drive
import generate, bars

dev, audio, a, b, model = torch.device(sys.argv[1]), sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
meta = dict(json.load(open("runs/meta.json")), bars=model, vocal_led=False)
for kv in sys.argv[6:]:
    k, v = kv.split("=", 1)
    try: meta[k] = json.loads(v)
    except ValueError: meta[k] = v
mel, wav22 = logmel(decode(audio)), decode(audio, 22050); CAP = {}; G = {}; RAW = {}
_br, _rs, _ps = generate.bar_rhythms, bars.rhythm_steps, generate.predict_steps
def bar_rhythms(meta_, wanted, probs, grid, *x, **kw):
    if meta_.get("honest") is False: x = (*x[:3], False, *x[4:])          # honest=false: without the "only where a sound starts" filter
    G["grid"] = grid; out, code = yield from _br(meta_, wanted, probs, grid, *x, **kw); G["out"] = {lv: tk for _, lv, tk, _ in out}; return out, code
def rhythm_steps(charts, vocab, temp):
    c = charts[0]; lv = [x["meter"] for x in charts]; c["_level"] = c["seed"][-1]          # (the level being written: the last number of its seed)
    pats = yield from _rs(charts, vocab, temp)
    CAP[c["_level"]] = dict(feats=np.asarray(c["feats"], np.float32), b0=c["b0"], allowed=c["allowed"], asks=lv, pats=pats); return pats
def predict_steps(mel_, bf, slot, style, pack=0, meter=0):
    p = yield from _ps(mel_, bf, slot, style, pack=pack, meter=meter); RAW[meter] = np.asarray(p, np.float32); return p
generate.bar_rhythms, bars.rhythm_steps, generate.predict_steps = bar_rhythms, rhythm_steps, predict_steps
placer = generate.load_placer(meta["placer"], dev)[0]; arrow = generate.load_arrows(meta["arrows"], dev)
song = drive(generate.timing_steps(mel, wav22, "trace", "", "x.ogg", meta, levels=meta.pop("only", None)), generate.fast_runner(meta, dev, placer, arrow)); g = G["grid"]   # only=[9,12]: just these levels
print(f"{audio.split('/')[-1][:30]} | {model} " + " ".join(sys.argv[6:])[:60] + f" | stretch {a:.0f}-{b:.0f} s against {2 * a - b:.0f}-{a:.0f} s (before / inside)")
for lv in (5, 9, 12, 15):
    c = CAP.get(lv)
    if c is None or lv not in RAW: continue
    nu, P, _ = c["feats"].shape; U = 2 if P == 24 else 1; step = 192 // (P * U); tick = 96 * c["b0"] * (2 // U) + step * np.arange(nu * P) if U == 2 else 192 * c["b0"] + step * np.arange(nu * P)
    t = g.time_at(tick / generate.TICKS); fr = np.round(t * 100).astype(int); p = 1 / (1 + np.exp(-c["feats"][..., 0].ravel())); heard = c["feats"][..., 2].ravel() > 0.5
    ok = ((np.asarray(c["allowed"], np.int64)[:, None] >> np.arange(P)) & 1).astype(bool).ravel(); raw = RAW[lv]
    pk = np.flatnonzero((raw[1:-1] >= 0.25) & (raw[1:-1] >= raw[:-2]) & (raw[1:-1] > raw[2:])) + 1; on = np.abs(pk[:, None] - fr[None, :]).min(1) <= 2
    cnt = lambda q, lo, hi: int((((np.asarray(q, np.int64)[:, None] >> np.arange(P)) & 1).astype(bool).ravel() & (t >= lo) & (t < hi)).sum())
    kept = G["out"].get(lv); kt = g.time_at(kept / generate.TICKS) if kept is not None else np.zeros(0)
    cells = []
    for lo, hi in ((2 * a - b, a), (a, b)):
        w = (t >= lo) & (t < hi); k = slice(int(lo * 100), int(hi * 100)); inpk = (pk >= lo * 100) & (pk < hi * 100)
        cells.append(f"expects {raw[k].sum() / 1.5:5.1f} | peaks {int(inpk.sum()):3d}, on the grid {int((inpk & on).sum()):3d} | seen 0.5+ {int((p[w] >= 0.5).sum()):3d}, 0.25+ {int((p[w] >= 0.25).sum()):3d}, sound starts {int(heard[w].sum()):3d} | allowed {int(ok[w].sum()):3d} of {int(w.sum())} | drafts "
                     + " ".join(f"{m}:{cnt(q, lo, hi)}" for m, q in zip(c["asks"], c["pats"])) + f" | kept {int(((kt >= lo) & (kt < hi)).sum())}"
                     + " | positions at 0.25+ on quarter / 8th / 16th / other lines: " + " / ".join(str(int((w & (p >= 0.25) & m).sum())) for m in (tick % 48 == 0, tick % 48 == 24, np.isin(tick % 48, (12, 36)), tick % 12 != 0)))
    print(f"  level {lv:2d} before: {cells[0]}\n           inside: {cells[1]}", flush=True)
