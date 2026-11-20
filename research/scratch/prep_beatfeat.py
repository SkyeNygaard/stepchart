"""11-20 (NOTEBOOK "f13"): per training chart and half bar, the beat finder's sureness at the half bar's two beats
(src/writer.py beat_feats, on the chart's own grid; data/beats_small0 from prep_beats_all.py) -> data/bars48w/beat.pkl
{fill.key(row): [half bars, 4] uint8 (x 255)}. Rows of a song without beat-finder output are left out (told nothing).
  python research/scratch/prep_beatfeat.py"""
import sys, pickle, pathlib, numpy as np
from multiprocessing import Pool
sys.path[:0] = ["src", "research/scratch"]
import prep_whole as W
from writer import beat_feats
key = lambda r: (r["song"], r["slot"], int(r["meter"]), int(r["b0"]), len(r["pat"]))


def one(job):
    song, group = job; f = pathlib.Path(f"data/beats_small0/{song}.npz"); out = {}
    if not f.exists(): return out
    s = W.G["index"][song]; lag = s["lag"]; p = 1 / (1 + np.exp(-np.load(f)["logits"].astype(np.float32)))
    for r in group:
        a, n0 = r["span"]; u0 = int(r["b0"]) + a + np.arange(n0); o = np.asarray(r["pat24"], np.int64)[a:a + n0]; c = None
        for cand in s["charts"]:
            if cand["slot"] != r["slot"] or cand["slot"] > 4: continue
            h24 = W.half_bars(cand, 24)
            if np.array_equal(np.array([h24.get(int(x), 0) for x in u0])[o >= 0], o[o >= 0]): c = cand; break
        if c is None: continue
        u = int(r["b0"]) + np.arange(len(r["pat"]))
        out[key(r)] = np.round(beat_feats(p, W.seconds(c, 2.0 * u) + lag / 100, W.seconds(c, 2.0 * u + 1.0) + lag / 100) * 255).astype(np.uint8)
    return out


if __name__ == "__main__":
    W.start(); out = {}; n = 0
    for split in W.SPLITS:
        rows = pickle.load(open(W.DST / f"{split}.pkl", "rb")); by = {}; n += len(rows)
        for r in rows: by.setdefault(r["song"], []).append(r)
        with Pool(6, initializer=W.start) as pool:
            for d in pool.imap_unordered(one, by.items(), chunksize=8): out.update(d)
        print(split, len(out), "charts so far", flush=True)
    pickle.dump(out, open(W.DST / "beat.pkl", "wb"))
    v = np.concatenate([x[::7] for x in list(out.values())[::20]]).astype(np.float32) / 255
    print(f"{len(out)} of {n} charts; sureness of a beat at a half bar's first / second beat, of a bar start: mean {v[:, 0].mean():.2f} / {v[:, 1].mean():.2f} / {v[:, 2].mean():.2f}; half bars under 0.5 at the first beat: {100 * (v[:, 0] < 0.5).mean():.0f}%")
