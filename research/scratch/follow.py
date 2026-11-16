"""python follow.py <device> <out> <audio...>: generate normal / follow vocals / follow drums; per level: steps and which part they sit on."""
import sys, json, torch, numpy as np, pathlib
sys.path.insert(0, "src")
torch.set_num_threads(6)
import generate as G, hear, stems_study as SS
from preview import chart_json
meta = json.load(open("runs/meta.json")); dev = torch.device(sys.argv[1])
models = (G.load_placer(meta["placer"], dev)[0], G.load_arrows(meta["arrows"], dev))
for path in sys.argv[3:]:
    fl = SS.onset_flags(hear.stems({"audio": path}, str(dev)))
    for follow in (None, "vocals", "drums"):
        info = G.make(path, out=sys.argv[2], meta=meta, models=models, dev=dev, follow=follow)
        d = chart_json(next(pathlib.Path(info["folder"]).glob("*.sm")))
        print(info["title"], "|", info["bpm"], "BPM")
        for c in d["charts"]:
            t = np.array(sorted({n[0] for n in c["notes"]})); f = fl[np.clip(np.round(t * 100).astype(int), 0, len(fl) - 1)]
            print(f"  level {c['meter']:2d}: {len(t):4d} steps, {len(t) / (t[-1] - t[0]):.2f}/s | on a drum hit {f[:, 0].mean():.2f}, on a voice sound {f[:, 3].mean():.2f}, voice without drum {(f[:, 3] & ~f[:, 0]).mean():.2f}", flush=True)
