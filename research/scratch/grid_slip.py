"""Is the tempo grid off in part of a song? Per 5 s: the moments the timing network alone is at least half sure of (0.25+,
hardest level asked) against the nearest eighth-note line of the grid the generator uses - how far off they are (median,
in ms and as a share of an eighth note; + = the sound comes after the line) and how tightly they agree (spread). A grid
that fits: offsets near 0. A grid that has slipped: a steady offset, tight. A different tempo: an offset that walks.
Also the beat tracker's own beats against the grid's quarter lines.
  python research/scratch/grid_slip.py <device> <audio> <from s> <to s> [level=12]"""
import sys, json, numpy as np, torch
sys.path.insert(0, "src")
from prep import decode, logmel
from nets import drive
import generate

dev, audio, a, b = torch.device(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4]); lv = int(sys.argv[5]) if len(sys.argv) > 5 else 12
meta = dict(json.load(open("runs/meta.json")), vocal_led=False); mel, wav22 = logmel(decode(audio)), decode(audio, 22050); G = {}; RAW = {}
_br, _ps, _ts = generate.bar_rhythms, generate.predict_steps, generate.track_steps
def bar_rhythms(meta_, wanted, probs, grid, *x, **kw):
    G["grid"] = grid; return (yield from _br(meta_, wanted, probs, grid, *x, **kw))
def predict_steps(mel_, bf, slot, style, pack=0, meter=0):
    p = yield from _ps(mel_, bf, slot, style, pack=pack, meter=meter); RAW[meter] = np.asarray(p, np.float32); return p
def track_steps(*x, **kw):
    out = yield from _ts(*x, **kw); G["beats"] = np.asarray(out[1], float); return out
generate.bar_rhythms, generate.predict_steps, generate.track_steps = bar_rhythms, predict_steps, track_steps
drive(generate.timing_steps(mel, wav22, "slip", "", "x.ogg", meta, levels=[lv]), generate.fast_runner(meta, dev, generate.load_placer(meta["placer"], dev)[0], generate.load_arrows(meta["arrows"], dev)))
g, raw, beats = G["grid"], RAW[lv], G["beats"]; pk = (np.flatnonzero((raw[1:-1] >= 0.25) & (raw[1:-1] >= raw[:-2]) & (raw[1:-1] > raw[2:])) + 1) / 100.0
def off(t, unit):                                                # seconds from the nearest grid line every `unit` beats, and that line's spacing
    bt = np.asarray(g.beat_at(t), float); near = np.round(bt / unit) * unit; return t - np.asarray(g.time_at(near), float), np.asarray(g.time_at(near + unit), float) - np.asarray(g.time_at(near), float)
bpm = 60.0 / float(np.median(np.diff(g.time_at(np.arange(8.0, 200.0))))); print(f"{audio.split('/')[-1][:30]}: grid {bpm:.2f} BPM; the tracker's beats: {len(beats)}, typical spacing {60 / np.median(np.diff(beats)):.2f} BPM")
print("  seconds | sure-ish moments | off the nearest 8th line: median ms (share of an 8th), spread ms | tracker beats off the grid's quarter lines: median ms, spread ms | tracker tempo there")
for s in range(a, b, 5):
    k = (pk >= s) & (pk < s + 5); kb = (beats >= s) & (beats < s + 5)
    if k.sum() < 3: print(f"  {s:3d}-{s + 5:3d} | {int(k.sum()):2d}"); continue
    d, sp = off(pk[k], 0.5); db = off(beats[kb], 1.0)[0] if kb.sum() else np.zeros(1)
    loc = np.diff(beats[(beats >= s - 1) & (beats < s + 6)])
    print(f"  {s:3d}-{s + 5:3d} | {int(k.sum()):2d} | {1000 * np.median(d):+6.0f} ms ({np.median(d / sp):+.2f}), spread {1000 * (np.percentile(d, 75) - np.percentile(d, 25)):4.0f} | {1000 * np.median(db):+6.0f} ms, spread {1000 * (db.max() - db.min()):4.0f} | {60 / np.median(loc) if len(loc) else 0:6.1f} BPM")
