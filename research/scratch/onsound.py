"""python onsound.py <cpu|mps> <stems 0|1> <out folder> <audio files...>: generate, then per level: steps, density, share of steps on a sound."""
import sys, json, torch, numpy as np, pathlib
sys.path.insert(0, "src")
torch.set_num_threads(6)
import generate as G
from preview import chart_json
from prep import logmel, decode
meta = json.load(open("runs/meta.json")); dev = torch.device(sys.argv[1]); stems = sys.argv[2] == "1"
models = (G.load_placer(meta["placer"], dev)[0], G.load_arrows(meta["arrows"], dev))
for path in sys.argv[4:]:
    info = G.make(path, out=sys.argv[3], meta=meta, models=models, dev=dev, stems=stems)
    ev = G.audible(logmel(decode(path)))
    d = chart_json(next(pathlib.Path(info["folder"]).glob("*.sm")))
    print(info["title"], info["bpm"], "BPM", "| with separated instruments" if stems else "| mixed sound only")
    for c in d["charts"]:
        t = np.array(sorted({n[0] for n in c["notes"]}))
        fr = np.clip(np.round(t * 100).astype(int), 0, len(ev) - 1)
        print(f"  level {c['meter']:2d}: {len(t):4d} steps, {len(t) / (t[-1] - t[0]):.2f}/s, on a sound in the mix {ev[fr].mean():.2f}", flush=True)
