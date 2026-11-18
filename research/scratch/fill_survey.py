"""Do our charts go empty where the music leaves the grid, and does a setting change that? Full songs through the
generator as the site runs it, level 12. Every 5 s window inside the chart with 5+ moments the timing network is half
sure of (0.25+) is sorted by the finer yardstick (slip_lib.pulse: pulse on our lines / pulse, shifted / no pulse); per
class: windows, steps the timing network expects per 5 s, steps our level-12 chart has per 5 s. And what the
sound-start filter is for: the level-12 chart's steps in near-silence (the mix 15 dB or more below the song's typical
level), and its steps with no sound start within 60 ms.
  python research/scratch/fill_survey.py <device> <rhythm model> [key=value ...] -- <audio> [<audio> ...]
  honest=false: without the "only where a sound starts" filter (generate.bar_rhythms, honest)."""
import sys, json, numpy as np, torch
sys.path[:0] = ["src", "research/scratch"]
from prep import decode, logmel
from nets import drive
from slip_lib import pulse
import generate, bars

k = sys.argv.index("--"); dev, model, sets, songs = torch.device(sys.argv[1]), sys.argv[2], sys.argv[3:k], sys.argv[k + 1:]; LV = 12
meta = dict(json.load(open("runs/meta.json")), bars=model, vocal_led=False)
for kv in sets:
    key, v = kv.split("=", 1)
    try: meta[key] = json.loads(v)
    except ValueError: meta[key] = v
G, RAW = {}, {}; _br, _ps = generate.bar_rhythms, generate.predict_steps
def bar_rhythms(meta_, wanted, probs, grid, *x, **kw):
    if meta_.get("honest") is False: x = (*x[:3], False, *x[4:])
    G["grid"] = grid; out, code = yield from _br(meta_, wanted, probs, grid, *x, **kw); G["out"] = {lv: tk for _, lv, tk, _ in out}; return out, code
def predict_steps(mel_, bf, slot, style, pack=0, meter=0):
    p = yield from _ps(mel_, bf, slot, style, pack=pack, meter=meter); RAW[meter] = np.asarray(p, np.float32); return p
generate.bar_rhythms, generate.predict_steps = bar_rhythms, predict_steps
run = generate.fast_runner(meta, dev, generate.load_placer(meta["placer"], dev)[0], generate.load_arrows(meta["arrows"], dev)); TOT = np.zeros((3, 3)); names = ("on our lines", "shifted", "no pulse"); QUIET = np.zeros(3)
for audio in songs:
    mel, wav22 = logmel(decode(audio)), decode(audio, 22050); G.clear(); RAW.clear()
    drive(generate.timing_steps(mel, wav22, "slip", "", "x.ogg", meta, levels=[LV]), run)
    if LV not in G.get("out", {}): print(f"{audio.split('/')[-1][:28]:28s} no level-{LV} chart"); continue
    g, raw = G["grid"], RAW[LV]; kt = np.asarray(g.time_at(G["out"][LV] / generate.TICKS), float)
    pk = (np.flatnonzero((raw[1:-1] >= 0.25) & (raw[1:-1] >= raw[:-2]) & (raw[1:-1] > raw[2:])) + 1) / 100.0; bt = np.asarray(g.beat_at(pk), float); S = np.zeros((3, 3))
    for s in range(int(kt.min() // 5) * 5 + 5, int(kt.max() // 5) * 5, 5):          # inside the chart
        w = (pk >= s) & (pk < s + 5)
        if w.sum() < 5: continue
        m = bt[w].mean(); c = pulse(bt[w], float(np.diff(np.asarray(g.time_at([m, m + 1]), float))[0]))[0]
        S[c] += [1, raw[s * 100:(s + 5) * 100].sum() / 1.5, ((kt >= s) & (kt < s + 5)).sum()]
    T = len(mel); fk = np.clip(np.round(kt * 100).astype(int), 0, T - 1); z = bars.onset_z(mel, T) > 0.5; low = bars.level_below(mel, T) >= 15
    near = np.lib.stride_tricks.sliding_window_view(np.pad(z, 6), 13).max(1)[fk]; QUIET += [len(kt), int(low[fk].sum()), int((~near).sum())]
    TOT += S; f = lambda c: f"{names[c]} {int(S[c, 0]):3d}: {S[c, 1] / max(S[c, 0], 1):5.1f} expected, {S[c, 2] / max(S[c, 0], 1):5.1f} written" if S[c, 0] else f"{names[c]}   0"
    print(f"{audio.split('/')[-1][:24]:24s} | {f(0)} | {f(1)} | {f(2)}", flush=True)
print(f"level-12 steps over all songs: {int(QUIET[0])}; in near-silence {int(QUIET[1])} ({100 * QUIET[1] / QUIET[0]:.2f}%); with no sound start within 60 ms {int(QUIET[2])} ({100 * QUIET[2] / QUIET[0]:.2f}%)")
print(f"ALL {len(songs)} songs, per 5 s: " + " | ".join(f"{names[c]} ({int(TOT[c, 0])} windows): {TOT[c, 1] / max(TOT[c, 0], 1):.1f} expected, {TOT[c, 2] / max(TOT[c, 0], 1):.1f} written" for c in range(3)))
