"""The rhythm writer's training data on a finer grid (NOTEBOOK 11-18, "Plan 6: a finer grid"): data/bars24hf -> data/bars48hf.
Every half bar's rhythm again, from the human chart's own step beats, on 48 positions a half bar (24 a beat: 4ths, 8ths,
12ths, 16ths, 24ths, 32nds, 48ths, 96ths; a 64th is off this grid too) instead of 24 (12 a beat). The sound (the store,
*_mel.npy), the sound-alike pointers and everything else are the same files (linked). Per row: "pat" = 48-position
rhythms (-1 = a step off the grid), "pat24" = the row's old rhythms (style codes are worked out from these, as before).
Each row is checked: its old 24-position rhythms must come out of the same chart again, half bar by half bar, wherever
they are known (the old data marked a whole bar unknown when one of its halves had a step off its grid).
Also writes stock.npz: every 48-position half-bar rhythm used at least 3 times in the training rows (train + extra),
most common first, token 0 = "other".
  python research/scratch/prep_fine48.py"""
import sys, os, pickle, collections, pathlib
sys.path[:0] = ["src"]
import numpy as np

SRC, DST = pathlib.Path("data/bars24hf"), pathlib.Path("data/bars48hf"); DST.mkdir(exist_ok=True)
charts = {}
for s in pickle.load(open("data/index.pkl", "rb")):
    for c in s["charts"]:
        if c["slot"] < 5:
            charts.setdefault((s["id"], c["slot"]), []).append(c)


def half_bars(c, P):
    """{half bar: rhythm on P positions, -1 if a step is off them} from the chart's step beats (48 ticks a beat)."""
    tk = np.round(np.asarray(c["beat"], np.float64)[c["is_step"]] * 48).astype(np.int64); step = 96 // P; out = {}
    for u, p in zip(tk // 96, tk % 96):
        v = out.get(int(u), 0)
        out[int(u)] = -1 if (p % step or v < 0) else v | (1 << int(p // step))
    return out


cnt = collections.Counter()
for split in ("val", "train", "extra", "valx"):
    if not (SRC / f"{split}.pkl").exists():
        continue
    rows, kept, bad = pickle.load(open(SRC / f"{split}.pkl", "rb")), [], 0
    for r in rows:
        n, u = len(r["pat"]), int(r["b0"]) + np.arange(len(r["pat"]))
        for c in charts.get((r["song"], int(r["slot"])), []):
            h24 = half_bars(c, 24); a, o = np.array([h24.get(int(x), 0) for x in u]), np.asarray(r["pat"], np.int64)
            if np.array_equal(a[o >= 0], o[o >= 0]):                     # (the old data marks a whole BAR off the grid when one of its halves is)
                h48 = half_bars(c, 48); r = dict(r, pat24=np.asarray(r["pat"], np.int64), pat=np.array([h48.get(int(x), 0) for x in u], np.int64)); kept.append(r); break
        else:
            bad += 1
    if split in ("train", "extra"):
        cnt.update(int(x) for r in kept for x in r["pat"] if x >= 0)
    pickle.dump(kept, open(DST / f"{split}.pkl", "wb"))
    print(f"{split}: {len(kept)} rows rebuilt, {bad} not matched to their chart (dropped)", flush=True)
for f in [*SRC.glob("*_mel.npy"), SRC / "sound_twins.pkl"]:
    if not (DST / f.name).exists():
        os.symlink(f.resolve(), DST / f.name)
vocab = np.array([-1] + [k for k, v in cnt.most_common(8191) if v >= 3], np.int64)
np.savez(DST / "stock.npz", vocab=vocab, P=48)
print(f"stock: {len(vocab) - 1} half-bar rhythms used 3+ times")
