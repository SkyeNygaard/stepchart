"""The rhythm network's inputs with the SOUND itself at every position (NOTEBOOK 11-17; Skye: "train the rhythm network
with sound to check if it changes anything"). data/bars24hx (what b11s learned from) -> data/bars24hs: per position the
three inputs it has now (the timing network's opinion, the loudness rise, "a sound starts here") followed by 24 new ones
read straight off the song's spectrogram: how loud each of 12 pitch bands is there (against the song's typical level) and
how fast each band is getting louder (largest within 20 ms of the position, as bars.near reads everything else).
Drums-down copies are left out (b11s was trained without them). CPU only.
Check built in: the positions are worked out again here from the chart; if they are the ones the stored inputs were read
at, the stored loudness-rise input must come out again exactly.
  python research/scratch/prep_sound.py [n charts per split, for a trial]"""
import sys, pickle, pathlib, shutil, numpy as np
sys.path[:0] = ["src", "research/scratch"]
import bars
SRC, DST, NB = "data/bars24hx", "data/bars24hs", 12
index = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}; n_try = int(sys.argv[1]) if len(sys.argv) > 1 else None
BANDS = np.array_split(np.arange(80), NB)

def chart_of(r):                                                # as train_aim.chart_of
    cs = [c for c in index[r["song"]]["charts"] if c["slot"] == r["slot"] and c["is_step"].sum() >= 16 and not c["n_stops"]]
    return next((c for c in cs if c.get("level", c["meter"]) == r["meter"]), cs[0])

def frames(c, lag, T, n_half):                                  # as bars.bar_view, 48 positions a bar
    sb = c["beat"][c["is_step"]]; b0 = int(np.floor(sb.min() / 4 + 1e-6)); gb = 4 * b0 + np.arange(n_half * 24) / 12.0
    spb = 60 / c["bpm_max"]; rb, rt = c["beat"], c["t"]; t = np.interp(gb, rb, rt)
    t = np.where(gb < rb[0], rt[0] - (rb[0] - gb) * spb, np.where(gb > rb[-1], rt[-1] + (gb - rb[-1]) * spb, t))
    return 2 * b0, np.clip(np.round(t * 100).astype(int) + lag, 0, T - 1)

def sound_of(sid):
    mel = np.asarray(np.load(f"data/feat/{sid}.npy", mmap_mode="r"), np.float32); b = np.stack([mel[:, i].mean(1) for i in BANDS], 1)
    level = np.clip((b - np.median(b)) / 3.0, -3, 3); rise = np.clip(np.concatenate([np.zeros((3, NB), np.float32), b[3:] - b[:-3]]), 0, 6) / 2.0
    return mel, level.astype(np.float32), rise.astype(np.float32)

pathlib.Path(DST).mkdir(exist_ok=True); last = (None,)
for split in ("val", "train"):
    rows = [r for r in pickle.load(open(f"{SRC}/{split}.pkl", "rb")) if not r.get("dd")][:n_try]; out = []; same = []; off = 0
    for n, r in enumerate(rows):
        if last[0] != r["song"]: last = (r["song"], *sound_of(r["song"]), None)
        _, mel, level, rise, z = last; c = chart_of(r); b0, fr = frames(c, index[r["song"]]["lag"], len(mel), len(r["pat"]))
        if b0 != r["b0"]: off += 1
        if n % 25 == 0 and b0 == r["b0"]:                         # the round trip: the stored loudness-rise input, again
            if z is None: z = bars.onset_z(mel, len(mel)); last = (*last[:4], z)
            same.append(float(np.mean(np.abs(np.clip(bars.near(z, fr), -2, 6).reshape(-1, 24) - r["feats"][..., 1].astype(np.float32)) < 0.02)))
        snd = np.concatenate([level[fr], np.stack([bars.near(rise[:, k], fr) for k in range(NB)], 1)], 1).reshape(-1, 24, 2 * NB)
        out.append(dict(r, feats=np.concatenate([r["feats"][..., :3], snd.astype(np.float16)], 2)))
        if n % 2000 == 0: print(split, n, "of", len(rows), flush=True)
    print(f"{split}: {len(out)} charts, {out[0]['feats'].shape[-1]} inputs per position | first bar as stored: {len(rows) - off} of {len(rows)} | round trip on {len(same)} charts: "
          f"stored loudness-rise input reproduced at {100 * np.mean(same):.2f}% of positions (worst chart {100 * np.min(same):.1f}%)", flush=True)
    assert off == 0 and np.mean(same) > 0.995, "the positions are not the ones the stored inputs were read at"
    if not n_try: pickle.dump(out, open(f"{DST}/{split}.pkl", "wb"))
if not n_try: shutil.copy(f"{SRC}/sound_twins.pkl", f"{DST}/sound_twins.pkl"); print("written", DST)
