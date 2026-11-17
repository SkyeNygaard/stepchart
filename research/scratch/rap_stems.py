"""Separated parts (Demucs, as src/hear.py stems) for every rap song - so the timing network can be shown rap with the
drums turned down, and scored on it - and for up to 150 held-out songs of the other new kinds (scoring only).
  python research/scratch/rap_stems.py [device=mps]"""
import sys, pickle, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
import hear
from kinds import kind, NEW

dev = sys.argv[1] if len(sys.argv) > 1 else "mps"; out = pathlib.Path("data/hear/stems")
S = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["lag_z"] >= 2.5 and abs(s["lag"]) <= 7 and s.get("q", 1) > 0]
todo = [s for s in S if kind(s) == "rap"] + [s for s in S if s["pack"] in NEW and s["split"] in ("val", "test") and kind(s) != "rap"][:150]
todo = [s for s in todo if not (out / f"{s['id']}.npy").exists()]
print(len(todo), "songs to separate on", dev, flush=True)
for i, s in enumerate(todo):
    try: np.save(out / f"{s['id']}.npy", hear.stems(s, dev).astype(np.float16))
    except Exception as e: print("FAILED", s["id"], repr(e)[:150], flush=True)
    if i % 50 == 0: print(" ", i, flush=True)
print("done", flush=True)
