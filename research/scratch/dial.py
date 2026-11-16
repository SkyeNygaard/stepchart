"""Which level does the density dial end up asking the bar model for? A few validation songs, human level sets. python dial.py [key=value ...]"""
import sys, json, pickle, pathlib, numpy as np, torch
sys.path.insert(0, "src")
from place import usable
from generate import make, load_placer
from arrows import load_model as load_arrows
meta = dict(json.load(open("runs/meta.json")), ddr_intro=True, dial_log=[])
for kv in sys.argv[1:]:
    k, v = kv.split("=", 1); meta[k] = json.loads(v) if v[0] in "0123456789[tfn-" else v
dev = torch.device("mps"); models = (load_placer(meta["placer"], dev)[0], load_arrows(meta["arrows"], dev))
songs = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == "val" and usable(s) and s["style"] == "ddr_ac"]; songs = songs[:: max(len(songs) // 30, 1)][:30][::3]
D = []
for s in songs:
    want = sorted({c["meter"] for c in s["charts"] if c["slot"] < 5 and 1 <= c["meter"] <= 19}); meta["dial_log"].clear()
    st = pathlib.Path(f"data/hear/stems/{s['id']}.npy")
    make(s["audio"], title=s["id"], out="/tmp/dial_out", style=s["style"], meta=meta, models=models, dev=dev, levels=want, honest=False, stems=np.load(st) if st.exists() else None)
    hn = {c["meter"]: int(c["is_step"].sum()) for c in s["charts"] if c["slot"] < 5}
    for slot, level, asks, counts, w in meta["dial_log"]:
        k = int(np.argmin([abs(c - w) for c in counts])); own = counts[asks.index(level)] if level in asks else None
        D.append((slot, level, asks[k] - level, own / w if own else np.nan, counts[k] / w, w / max(hn.get(level, 0), 1)))
        print(f"  {s['id']} slot {slot} level {level:2d}: asked as level {asks[k]:2d} ({asks[k] - level:+d}); steps at its own level {own} vs wanted {w:.0f} (human chart {hn.get(level)}); counts by ask {dict(zip(asks, counts))}")
D = np.array(D)
for sl in range(5):
    m = D[:, 0] == sl
    if m.any(): print(f"slot {sl}: {m.sum()} charts; ask minus level: mean {D[m, 2].mean():+.1f}, share asked 2+ higher {np.mean(D[m, 2] >= 2):.0%}; steps at own level / wanted {np.nanmean(D[m, 3]):.2f}; wanted / human count {np.median(D[m, 5]):.2f}")
