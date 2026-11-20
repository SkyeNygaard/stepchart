"""11-20 (NOTEBOOK "f13"; Skye: "level the songs in the same way. Same highest volume"): how loud each training song's
loud parts are, as the writer hears sound - per 10 ms frame the mean of the log-mel bands (data/feat), and of those the
95th percentile over the song (the loud parts; not the single loudest instant, which one click would set).
-> data/bars48w/level.pkl {"song": {id: level}, "ref": the median over the training songs}. A song is levelled by adding
(ref - its level) to its sound in the same log units (src/writer.py level_shift does the same when it writes a chart).
  python research/scratch/prep_level.py"""
import sys, pickle, numpy as np
from multiprocessing import Pool
sys.path[:0] = ["src", "research/scratch"]
from writer import level_of


def one(sid):
    return sid, level_of(np.load(f"data/feat/{sid}.npy", mmap_mode="r"))


if __name__ == "__main__":
    rows = {s: pickle.load(open(f"data/bars48w/{s}.pkl", "rb")) for s in ("val", "valx", "train", "extra")}
    songs = sorted({r["song"] for v in rows.values() for r in v}); train = {r["song"] for s in ("train", "extra") for r in rows[s]}
    with Pool(4) as pool: lv = dict(pool.imap_unordered(one, songs, chunksize=16))
    t = np.array([lv[s] for s in train]); ref = float(np.median(t))
    pickle.dump({"song": lv, "ref": ref}, open("data/bars48w/level.pkl", "wb"))
    print(f"{len(lv)} songs; training songs' level: median {ref:.3f} (5th-95th percentile {np.percentile(t, 5):.3f} to {np.percentile(t, 95):.3f}, in log units; 1 unit = 8.7 dB) -> shifts of {ref - np.percentile(t, 95):+.2f} to {ref - np.percentile(t, 5):+.2f}")
