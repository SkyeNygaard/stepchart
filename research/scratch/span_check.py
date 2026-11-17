"""Steps inside named stretches of one full song, per level asked (charts as written), for several rhythm networks with the
intensity push on and off - does the push empty the quiet stretches? (Wesley's Theory 3:00-3:30: rap, no drums.)
  python research/scratch/span_check.py <device> <audio> <from s> <to s> <model>[:key=value[,key=value]] ..."""
import sys, json, numpy as np, torch
sys.path.insert(0, "src")
from prep import decode, logmel
from nets import drive
import generate

dev, audio, a, b = torch.device(sys.argv[1]), sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
mel, wav22 = logmel(decode(audio)), decode(audio, 22050); WROTE = []; _br = generate.bar_rhythms
def bar_rhythms(*x, **kw):
    out, code = yield from _br(*x, **kw); WROTE[:] = [(lv, tk) for _, lv, tk, _ in out]; return out, code
generate.bar_rhythms = bar_rhythms
for spec in sys.argv[5:]:
    model, _, sets = spec.partition(":"); meta = dict(json.load(open("runs/meta.json")), bars=model, vocal_led=False)
    for kv in filter(None, sets.split(",")):
        k, v = kv.split("="); meta[k] = json.loads(v) if v[0] in "0123456789-[" else v
    placer = generate.load_placer(meta["placer"], dev)[0]; arrow = generate.load_arrows(meta["arrows"], dev)
    song = drive(generate.timing_steps(mel, wav22, "span", "", "x.ogg", meta), generate.fast_runner(meta, dev, placer, arrow)); g = song["grid"]
    rows = []
    for lv, tk in sorted(WROTE, key=lambda x: x[0]):
        t = g.time_at(tk / generate.TICKS); gap = np.diff(t); rows.append((lv, int(((t >= a) & (t < b)).sum()), int((gap > 10).sum()), float(gap.max()) if len(gap) else 0))
    print(f"{spec:28s} steps in {a:.0f}-{b:.0f} s by level asked: " + " ".join(f"{lv}:{n}" for lv, n, _, _ in rows) + f" | rests over 10 s, typical per level {np.median([r[2] for r in rows]):.0f}, longest rest typical {np.median([r[3] for r in rows]):.0f} s", flush=True)
