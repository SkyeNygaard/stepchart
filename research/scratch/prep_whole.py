"""The rhythm writer's training data over the WHOLE song (NOTEBOOK 11-20, "f11"): data/bars48hf -> data/bars48w.
Until now a chart's row began at its first stepped half bar and ended at its last, so the writer never saw music a human
left without steps. Here every row covers the whole audio on the chart's own grid, from the first bar line at or after
the audio's start to the last one before its end; half bars the human did not step are the empty rhythm (0), as inside a
chart. The sound store is cut again for the longer range (same slices where the old rows were: checked byte for byte).
Per row, new:
  span      (first half bar of the old row inside the new one, its length): where the human's chart is
  twin, alike   bars.sound_twins over the whole song, as src/writer.py works them out when it writes a whole song
  peak      the chart's busiest 2 seconds, steps a second
  quiet     its steps a second in the quietest fifth of the song's 5 s windows (generate.intensity, whole audio) as a
            share of its own pace (first step to last)
"feats" [half bars, 1, 1] = the half bar's number in the new store (val, train, valx, extra in that order, from 1).
  python research/scratch/prep_whole.py [n songs per split, for a trial: nothing is written]"""
import sys, pickle, pathlib, shutil, numpy as np
from multiprocessing import Pool
sys.path[:0] = ["src", "research/scratch"]
import bars
from generate import intensity
SRC, OLD, DST, S, M, NB = pathlib.Path("data/bars48hf"), pathlib.Path("data/bars24hf"), pathlib.Path("data/bars48w"), 96, 4, 40
PATCH = np.arange(S + 2 * M); SPLITS = ("val", "train", "valx", "extra"); G = {}


def start():
    G["index"] = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}; first = 1; G["old"] = []
    for s in SPLITS if OLD.exists() else ():                    # the byte-for-byte check (passed 11-20) is skipped once data/bars24hf is gone (11-22)                                               # the old store, numbered as fine_lib.use numbers it
        mel = np.load(OLD / f"{s}_mel.npy", mmap_mode="r"); G["old"].append((first, mel)); first += len(mel)


def half_bars(c, P):                                              # as prep_fine48.half_bars
    tk = np.round(np.asarray(c["beat"], np.float64)[c["is_step"]] * 48).astype(np.int64); step = 96 // P; out = {}
    for u, p in zip(tk // 96, tk % 96):
        v = out.get(int(u), 0); out[int(u)] = -1 if (p % step or v < 0) else v | (1 << int(p // step))
    return out


def seconds(c, gb):                                               # the chart's grid: beats -> seconds of the chart's own clock (as prep_fine.frames)
    spb = 60 / c["bpm_max"]; rb, rt = c["beat"], c["t"]; t = np.interp(gb, rb, rt)
    return np.where(gb < rb[0], rt[0] - (rb[0] - gb) * spb, np.where(gb > rb[-1], rt[-1] + (gb - rb[-1]) * spb, t))


def beat_at(c, t):                                                # and back (no chart here has a stop, so time rises with the beat)
    spb = 60 / c["bpm_max"]; rb, rt = c["beat"], c["t"]
    return rb[0] - (rt[0] - t) / spb if t < rt[0] else rb[-1] + (t - rt[-1]) / spb if t > rt[-1] else float(np.interp(t, rt, rb))


def one(job):
    song, group = job; s = G["index"][song]; lag = s["lag"]; mel = np.load(f"data/feat/{song}.npy", mmap_mode="r"); T = len(mel)
    melf = np.asarray(mel, np.float32); m40 = np.clip(np.round((melf.reshape(T, NB, 2).mean(2) + 6.0) * (255 / 12.0)), 0, 255).astype(np.uint8); arc = intensity(melf)
    nq = len(arc) // 500; loud = np.array([arc[k * 500:(k + 1) * 500].mean() for k in range(nq)]); quietest = np.argsort(loud)[:max(nq // 5, 1)] if nq >= 5 else None
    grids, segs, out, at, bad = [], [], [], 0, 0
    for r in group:
        n0, b0 = len(r["pat"]), int(r["b0"]); u0 = b0 + np.arange(n0); c = None
        for cand in s["charts"]:
            if cand["slot"] != r["slot"] or cand["slot"] > 4: continue
            h24 = half_bars(cand, 24); a, o = np.array([h24.get(int(x), 0) for x in u0]), np.asarray(r["pat24"], np.int64)
            if np.array_equal(a[o >= 0], o[o >= 0]): c = cand; break
        if c is None: bad += 1; continue
        lo = min(2 * int(np.ceil(beat_at(c, -lag / 100) / 4 - 1e-9)), b0 - b0 % 2); hi = max(2 * int(np.floor(beat_at(c, (T - 1 - lag) / 100) / 4 + 1e-9)), b0 + n0 + (b0 + n0) % 2); n = hi - lo
        fr = np.clip(np.round(seconds(c, 2.0 * lo + np.arange(-M, n * S + M) * (2.0 / S)) * 100).astype(int) + lag, 0, T - 1)
        g = next((g for g in grids if g[2] == (lo, hi) and (lambda d: d.max() <= 1 and (d > 0).mean() < 0.01)(np.abs(fr - g[0]))), None)
        if g is None:
            edges = (np.round(seconds(c, 2.0 * (lo + np.arange(n + 1))) * 100) + lag) / 100.0
            g = (fr, at, (lo, hi), bars.sound_twins(mel, edges, lo), len(segs)); grids.append(g); segs.append(m40[fr[np.arange(n)[:, None] * S + PATCH[None]]]); at += n
        h48, h24 = half_bars(c, 48), half_bars(c, 24); u = lo + np.arange(n); pat = np.array([h48.get(int(x), 0) for x in u], np.int64)
        assert np.array_equal(pat[b0 - lo:b0 - lo + n0], np.asarray(r["pat"], np.int64)), (song, r["slot"], r["meter"])      # the old row, unchanged, inside the new one
        old = np.asarray(r["feats"][:, 0, 0]).round().astype(np.int64); was = np.zeros((n0, S + 2 * M, NB), np.uint8)
        for first, om in G["old"]:
            k = (old >= first) & (old < first + len(om)); was[k] = om[old[k] - first]
        same = float(np.mean(was != segs[g[4]][b0 - lo:b0 - lo + n0])) if G["old"] else 0.0      # share of bytes that differ (0 = byte for byte)      # the sound of the old half bars, byte for byte
        ts = np.unique(np.asarray(c["t"], np.float64)[c["is_step"]]); pace = len(ts) / max(ts[-1] - ts[0], 1.0); ta = ts + lag / 100
        peak = float((np.searchsorted(ts, ts + 2.0, "left") - np.arange(len(ts))).max() / 2.0)
        quiet = float(np.mean([((ta >= 5 * k) & (ta < 5 * k + 5)).sum() / 5.0 for k in quietest]) / pace) if quietest is not None else 0.5
        tn = np.zeros((n, 24), np.float32); tn[b0 - lo:b0 - lo + n0] = r["tn"]
        out.append((dict({k: v for k, v in r.items() if k not in ("feats", "tn", "pat", "pat24", "b0")}, b0=lo, pat=pat, pat24=np.array([h24.get(int(x), 0) for x in u], np.int64), tn=tn,
                         span=(b0 - lo, n0), twin=g[3][0], alike=g[3][1], peak=peak, quiet=quiet), g[1], n, same))
    return song, out, segs, at, bad


if __name__ == "__main__":
    n_try = next((int(a) for a in sys.argv[1:] if a.isdigit()), None); start(); first = 1
    if not n_try: DST.mkdir(exist_ok=True)
    for split in SPLITS:
        rows = pickle.load(open(SRC / f"{split}.pkl", "rb")); by = {}
        for r in rows: by.setdefault(r["song"], []).append(r)
        jobs = list(by.items())[:n_try]; store, out, at, bad, diff, added, worst = [], [], 0, 0, 0, 0, 0.0
        with Pool(8, initializer=start) as pool:
            for k, (song, res, segs, n_at, b) in enumerate(pool.imap(one, jobs, chunksize=2)):
                for r, g_at, n, same in res:
                    r["feats"] = (first + at + g_at + np.arange(n, dtype=np.float32))[:, None, None]; out.append(r); diff += same > 0; worst = max(worst, same); added += n - r["span"][1]
                store.extend(segs); at += n_at; bad += b
                if k % 500 == 0: print(split, k, "of", len(jobs), "songs", flush=True)
        store = np.concatenate(store); assert len(store) == at
        print(f"{split}: {len(out)} charts of {len(jobs)} songs ({bad} rows not matched to their chart); {at} half bars stored ({store.nbytes / 1e9:.2f} GB); "
              f"{added} unstepped half bars added to {sum(r['span'][1] for r in out)} ({100 * added / max(sum(r['span'][1] for r in out), 1):.1f}%); "
              f"rows whose old sound did not come out byte for byte: {diff} (they share another chart's slices, a frame apart in places; most bytes differing in any row: {100 * worst:.2f}%)", flush=True)
        if not n_try:
            np.save(DST / f"{split}_mel.npy", store); pickle.dump(out, open(DST / f"{split}.pkl", "wb"))
        first += at; del store
    if not n_try:
        shutil.copy(SRC / "stock.npz", DST / "stock.npz"); print("written", DST)
