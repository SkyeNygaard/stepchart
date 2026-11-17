"""A timing network alone, by kind of music, on songs it was never trained on (validation + test; up to 60 a kind):
overlap of its steps with the human chart (told the level; as many steps taken as the human chart has), and how many
steps it expects per human step - with the song as it is, and with the drums removed where the song has separated parts
(rap_stems.py). "Unsure on rap without drums" shows as few expected steps there.
  python research/scratch/kind_bench.py <model> [<model> ...]"""
import sys, pathlib, numpy as np, torch
sys.path[:0] = ["src", "research/scratch"]
from place import index, usable, song_inputs, onset_frames, peaks, prf, STYLES
from place3 import load_model, predict3, condition
from drumless import without, stems_of
from kinds import kind

dev = torch.device("mps"); G = {}
PICK = {s["id"] for s in [s for s in index() if s["split"] == "val" and usable(s)][::4][:60]}      # the songs training picks its best round on (place3.train): left out
for s in index():
    if s["split"] in ("val", "test") and s["id"] not in PICK and usable(s) and s.get("q", 1) > 0 and pathlib.Path(f"data/beats/{s['id']}.npz").exists():
        k = kind(s); G.setdefault(("old, official" if s.get("gold") else "old, fan-made") if k == "old" else k, []).append(s)
G = {k: v[::max(1, len(v) // 60)][:60] for k, v in G.items()}
for name in sys.argv[1:]:
    model, ck = load_model(name, dev); key = ck.get("level_key", "meter")
    print(f"model {name}: overlap with the human chart | steps expected per human step ; the same with the drums removed (songs with separated parts)")
    for k in ("rap", "kpop", "rock", "other new", "old, official", "old, fan-made"):
        A, B = [], []
        for s in G.get(k, []):
            mel, beat = song_inputs(s); mel = np.asarray(mel, np.float32); st = stems_of(s)
            for c in s["charts"]:
                if c["slot"] > 4 or c["is_step"].sum() < 30: continue
                pack, meter, _ = condition(s, c, "level", key); ref = onset_frames(s, c)
                for m, out in ((mel, A), (None if st is None else without(mel, st, 0), B)):
                    if m is None: continue
                    p = predict3(model, m, beat, c["slot"], STYLES[s["style"]], dev, pack, meter); out.append((prf(ref, peaks(p, count=len(ref))[0])[2], float(p.sum()) / len(ref) / 1.5))
        A, B = np.array(A).reshape(-1, 2), np.array(B).reshape(-1, 2)
        print(f"  {k:14s} {len(G.get(k, [])):3d} songs {len(A):4d} charts: {A[:, 0].mean():.3f} | {np.median(A[:, 1]):.2f} ; " + (f"{len(B):4d} charts: {B[:, 0].mean():.3f} | {np.median(B[:, 1]):.2f}" if len(B) else "no separated songs"), flush=True)
