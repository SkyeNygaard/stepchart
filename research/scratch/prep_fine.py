"""The rhythm network's inputs as THE SONG ITSELF (NOTEBOOK 11-17, "the merged rhythm network"): data/bars24hx (what b11s
learned from) -> data/bars24hf. Per half bar the spectrogram read on the chart's own grid: S = 96 slices (four per
position) and M = 4 more either side, 40 pitch bands (the stored 80 averaged in pairs), 8 bits (-6 .. 6 in the stored
log units). Charts of one song on one grid share their half bars, so the store is per song, not per chart:
  <split>_mel.npy   [half bars, S + 2M, 40] uint8
  <split>.pkl       the charts; "feats" [half bars, 24, 1] is now the NUMBER of each half bar in the store (1-based over
                    val then train; 0 = none) - fine_lib.Front looks the sound up by it - and "tn" [half bars, 24] keeps
                    the timing network's opinion, for the hearing check only (never an input).
Drums-down copies are left out (b11s was trained without them). CPU only.
Check built in: position k of a half bar is slice M + 4k; the stored loudness-rise input, read again at those slices'
frames, must come out exactly (as prep_sound.py checks).
  python research/scratch/prep_fine.py [n charts per split, for a trial]
  python research/scratch/prep_fine.py extra [n]     the songs that are only in the wider set (data/bars24hy: the fan packs of
                     11-16): valx_mel.npy / valx.pkl and extra_mel.npy / extra.pkl, numbered on after val and train"""
import sys, pickle, pathlib, shutil, numpy as np
sys.path[:0] = ["src", "research/scratch"]
import bars
SRC, DST, S, M, NB = "data/bars24hx", "data/bars24hf", 96, 4, 40
index = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}; n_try = next((int(a) for a in sys.argv[1:] if a.isdigit()), None); extra = "extra" in sys.argv[1:]

def chart_of(r):                                                # as train_aim.chart_of
    cs = [c for c in index[r["song"]]["charts"] if c["slot"] == r["slot"] and c["is_step"].sum() >= 16 and not c["n_stops"]]
    return next((c for c in cs if c.get("level", c["meter"]) == r["meter"]), cs[0])

def frames(c, lag, T, u0, n):                                   # the 10 ms frame of every slice of half bars u0 .. u0+n-1, M before to M after
    gb = 2.0 * u0 + np.arange(-M, n * S + M) * (2.0 / S)        # in beats: a half bar is two
    spb = 60 / c["bpm_max"]; rb, rt = c["beat"], c["t"]; t = np.interp(gb, rb, rt)
    t = np.where(gb < rb[0], rt[0] - (rb[0] - gb) * spb, np.where(gb > rb[-1], rt[-1] + (gb - rb[-1]) * spb, t))
    return np.clip(np.round(t * 100).astype(int) + lag, 0, T - 1)

pathlib.Path(DST).mkdir(exist_ok=True); first = 1; PATCH = np.arange(S + 2 * M)
if extra:
    old = {s: {r["song"] for r in pickle.load(open(f"{SRC}/{s}.pkl", "rb"))} for s in ("val", "train")}; SRC = "data/bars24hy"
    first = 1 + sum(len(np.load(f"{DST}/{s}_mel.npy", mmap_mode="r")) for s in ("val", "train"))
for split, name in ((("val", "valx"), ("train", "extra")) if extra else (("val", "val"), ("train", "train"))):
    rows = [r for r in pickle.load(open(f"{SRC}/{split}.pkl", "rb")) if not r.get("dd") and not (extra and r["song"] in old[split])][:n_try]; by = {}; same = []
    for r in rows: by.setdefault(r["song"], []).append(r)
    store, out, at, n_grids = [], [], 0, 0
    for n, (song, group) in enumerate(by.items()):
        mel = np.asarray(np.load(f"data/feat/{song}.npy", mmap_mode="r"), np.float32); T = len(mel); z = None
        lo = min(r["b0"] for r in group); hi = max(r["b0"] + len(r["pat"]) for r in group); grids = []      # (frames of the song's half bars lo .. hi, where they sit in the store)
        m40 = np.clip(np.round((mel.reshape(T, NB, 2).mean(2) + 6.0) * (255 / 12.0)), 0, 255).astype(np.uint8)
        for r in group:
            a = r["b0"] - lo; k = len(r["pat"]); fr = frames(chart_of(r), index[song]["lag"], T, lo, hi - lo); mine = slice(S * a, S * (a + k) + 2 * M)
            # a chart's grid comes from its own rows; charts of a song agree unless the tempo changes between rows. Shared
            # when no slice of this chart is more than one frame (10 ms) from the stored grid's and under 1% differ at all.
            g = next((g for g in grids if (lambda d: d.max() <= 1 and (d > 0).mean() < 0.01)(np.abs(fr[mine] - g[0][mine]))), None)
            if g is None:
                g = (fr, at); grids.append(g); store.append(m40[fr[np.arange(hi - lo)[:, None] * S + PATCH[None]]]); at += hi - lo
            if len(same) < 400 and n % 5 == 0:                    # the round trip, at the frames the chart will be READ at (the shared grid's)
                z = bars.onset_z(mel, T) if z is None else z; pos = g[0][M + S * a + 4 * np.arange(24 * k)]
                same.append(float(np.mean(np.abs(np.clip(bars.near(z, pos), -2, 6).reshape(-1, 24) - r["feats"][..., 1].astype(np.float32)) < 0.02)))
            out.append(dict(r, tn=r["feats"][..., 0].copy(), feats=np.repeat((first + g[1] + a + np.arange(k, dtype=np.float32))[:, None, None], 24, 1)))
        n_grids += len(grids)
        if n % 500 == 0: print(name, n, "of", len(by), "songs", flush=True)
    store = np.concatenate(store); assert len(store) == at
    print(f"{name}: {len(out)} charts on {n_grids} grids of {len(by)} songs; {at} half bars stored ({store.nbytes / 1e9:.2f} GB; a store per chart would be "
          f"{sum(len(r['pat']) for r in out) * store[0].size / 1e9:.2f} GB) | round trip on {len(same)} charts: stored loudness-rise input reproduced at "
          f"{100 * np.mean(same):.2f}% of positions (worst chart {100 * np.min(same):.1f}%)", flush=True)
    assert np.mean(same) > 0.995, "the slices are not where the stored inputs were read"
    if not n_try:
        np.save(f"{DST}/{name}_mel.npy", store); pickle.dump(out, open(f"{DST}/{name}.pkl", "wb"))
    first += at
if not n_try: shutil.copy(f"{SRC}/sound_twins.pkl", f"{DST}/sound_twins.pkl"); print("written", DST)
