"""How much of a full song is off the tempo grid, and is that where our charts go empty? (Wesley's Theory 3:00-3:35: an
interlude whose beat sits 70 ms off the song's one steady grid; every moment the timing network is half sure of falls
between the note lines and the rhythm network writes nothing - grid_slip.py.)
Per song, in 5 s windows that hold 5+ moments the timing network alone is at least half sure of (0.25+, level 12):
  on the grid   the moments sit within 15% of an eighth note of the nearest eighth line (median), tightly (spread under 60 ms)
  off the grid  otherwise (shifted, or loose)
and for each kind: steps the timing network expects per 5 s, and steps our level-12 chart has per 5 s.
  python research/scratch/slip_survey.py <device> <rhythm model> [key=value ...] -- <audio> [<audio> ...]"""
import sys, json, numpy as np, torch
sys.path.insert(0, "src")
from prep import decode, logmel
from nets import drive
import generate

k = sys.argv.index("--"); dev, model, sets, songs = torch.device(sys.argv[1]), sys.argv[2], sys.argv[3:k], sys.argv[k + 1:]; LV = 12
meta = dict(json.load(open("runs/meta.json")), bars=model, vocal_led=False)
for kv in sets:
    key, v = kv.split("=", 1)
    try: meta[key] = json.loads(v)
    except ValueError: meta[key] = v
G, RAW = {}, {}; _br, _ps = generate.bar_rhythms, generate.predict_steps
def bar_rhythms(meta_, wanted, probs, grid, *x, **kw):
    G["grid"] = grid; out, code = yield from _br(meta_, wanted, probs, grid, *x, **kw); G["out"] = {lv: tk for _, lv, tk, _ in out}; return out, code
def predict_steps(mel_, bf, slot, style, pack=0, meter=0):
    p = yield from _ps(mel_, bf, slot, style, pack=pack, meter=meter); RAW[meter] = np.asarray(p, np.float32); return p
generate.bar_rhythms, generate.predict_steps = bar_rhythms, predict_steps
run = generate.fast_runner(meta, dev, generate.load_placer(meta["placer"], dev)[0], generate.load_arrows(meta["arrows"], dev)); TOT = np.zeros((2, 3))
for audio in songs:
    mel, wav22 = logmel(decode(audio)), decode(audio, 22050); G.clear(); RAW.clear()
    drive(generate.timing_steps(mel, wav22, "slip", "", "x.ogg", meta, levels=[LV]), run)
    if LV not in G.get("out", {}): print(f"{audio.split('/')[-1][:28]:28s} no level-{LV} chart"); continue
    g, raw = G["grid"], RAW[LV]; kt = np.asarray(g.time_at(G["out"][LV] / generate.TICKS), float)
    pk = (np.flatnonzero((raw[1:-1] >= 0.25) & (raw[1:-1] >= raw[:-2]) & (raw[1:-1] > raw[2:])) + 1) / 100.0
    bt = np.asarray(g.beat_at(pk), float); near = np.round(bt * 2) / 2; d = pk - np.asarray(g.time_at(near), float); sp = np.asarray(g.time_at(near + 0.5), float) - np.asarray(g.time_at(near), float)
    S = np.zeros((2, 3)); offs = []
    for s in range(int(kt.min() // 5) * 5 + 5, int(kt.max() // 5) * 5, 5):          # inside the chart
        w = (pk >= s) & (pk < s + 5)
        if w.sum() < 5: continue
        bad = int(abs(np.median(d[w] / sp[w])) > 0.15 or np.percentile(d[w], 75) - np.percentile(d[w], 25) > 0.06)
        S[bad] += [1, raw[s * 100:(s + 5) * 100].sum() / 1.5, ((kt >= s) & (kt < s + 5)).sum()]
        if bad: offs.append(s)
    TOT += S; f = lambda r: f"{r[1] / max(r[0], 1):5.1f} expected, {r[2] / max(r[0], 1):5.1f} written per 5 s"
    print(f"{audio.split('/')[-1][:28]:28s} {len(mel) / 6000:.1f} min | off the grid {100 * S[1, 0] / max(S[:, 0].sum(), 1):4.0f}% of windows ({int(S[1, 0])} of {int(S[:, 0].sum())}) | on the grid: {f(S[0])} | off: {f(S[1])} | off at: " + " ".join(map(str, offs))[:90], flush=True)
f = lambda r: f"{r[1] / max(r[0], 1):5.1f} expected, {r[2] / max(r[0], 1):5.1f} written per 5 s"
print(f"ALL {len(songs)} songs: off the grid {100 * TOT[1, 0] / TOT[:, 0].sum():.0f}% of windows ({int(TOT[1, 0])} of {int(TOT[:, 0].sum())}) | on the grid: {f(TOT[0])} | off: {f(TOT[1])}")
