"""Stretches of a song that really have no drums in them (not drums we turned down): does the human still step there, and
does a timing network alone expect those steps? (Wesley's Theory 3:00-3:30: rap over no drums, left near-empty.)
A drum-free stretch: 4 s or more where the separated drum part, averaged over 1 s, is 20 dB or more below its typical level
in the song, and the mix itself is not near-silent (within 15 dB of its typical level). Songs with separated parts only.
Per kind of music, inside those stretches and in the rest of the chart (first step to last):
  human steps a second | steps the network expects per human step     (held-out songs; told the chart's own level)
and how much of that there is among the TRAINING songs that have separated parts (what a network could learn it from).
  python research/scratch/quiet_drums.py <model> [<model> ...]"""
import sys, pathlib, numpy as np, torch
sys.path[:0] = ["src", "research/scratch"]
from place import index, usable, song_inputs, onset_frames, STYLES
from place3 import load_model, predict3, condition
from kinds import kind
import bars

def drum_free(st, mel):
    T = len(mel); B = 3 * st[:, :20].astype(np.float32) - 4; pw = np.exp(2 * B).sum(1)        # the drum part's power per frame
    db = 10 * np.log10(np.convolve(np.pad(pw, 50, "edge"), np.ones(100) / 100, "valid")[:len(pw)] + 1e-9)
    m = np.zeros(T, bool); n = min(T, len(db)); m[:n] = (db[:n] <= np.median(db) - 20) & (bars.level_below(mel, T)[:n] <= 15)
    edge = np.flatnonzero(np.diff(np.r_[0, m.astype(int), 0]))                                # runs shorter than 4 s do not count
    for a, b in zip(edge[::2], edge[1::2]):
        if b - a < 400: m[a:b] = False
    return m

if __name__ == "__main__":
    t = np.zeros((3000, 88), np.float16); t[:, :20] = 3.0; t[1000:2000, :20] = 0.5; mm = np.zeros((3000, 80), np.float32)
    assert drum_free(t, mm)[1100:1900].all() and not drum_free(t, mm)[:900].any() and not drum_free(t, mm)[2100:].any()
    dev = torch.device("mps"); have = lambda s: pathlib.Path(f"data/hear/stems/{s['id']}.npy").exists() and pathlib.Path(f"data/beats/{s['id']}.npz").exists()
    PICK = {s["id"] for s in [s for s in index() if s["split"] == "val" and usable(s)][::4][:60]}
    name_of = lambda s: (("old, official" if s.get("gold") else "old, fan-made") if kind(s) == "old" else kind(s))
    S = [s for s in index() if usable(s) and s.get("q", 1) > 0 and have(s) and s["id"] not in PICK and s["split"] in ("train", "val", "test")]
    models = [(n, *load_model(n, dev)) for n in sys.argv[1:]]; R = {}
    for s in S:
        mel, beat = song_inputs(s); mel = np.asarray(mel, np.float32); free = drum_free(np.load(f"data/hear/stems/{s['id']}.npy", mmap_mode="r"), mel)
        held = s["split"] != "train"; k = (name_of(s), held)
        for c in s["charts"]:
            if c["slot"] > 4 or c["is_step"].sum() < 30: continue
            ref = np.clip(onset_frames(s, c), 0, len(mel) - 1); span = np.zeros(len(mel), bool); span[ref.min():ref.max() + 1] = True
            row = [float((free & span).sum()) / 100, float((~free & span).sum()) / 100, float(free[ref].sum()), float((~free[ref]).sum())]
            if held:
                for n, model, ck in models:
                    pack, meter, _ = condition(s, c, "level", ck.get("level_key", "meter")); p = predict3(model, mel, beat, c["slot"], STYLES[s["style"]], dev, pack, meter)[:len(mel)]
                    q = np.zeros(len(mel), np.float32); q[:len(p)] = p; row += [float(q[free & span].sum()) / 1.5, float(q[~free & span].sum()) / 1.5]
            R.setdefault(k, []).append((s["id"], row))
    for held in (True, False):
        print("HELD-OUT songs (validation and test)" if held else "TRAINING songs that have separated parts")
        for kd in ("rap", "kpop", "rock", "other new", "old, official", "old, fan-made"):
            rows = R.get((kd, held), [])
            if not rows: continue
            A = np.array([r for _, r in rows]); t = A.sum(0); songs = len({i for i, _ in rows}); withfree = len({i for i, r in rows if r[0] >= 4})
            line = f"  {kd:14s} {songs:3d} songs ({withfree} with a drum-free stretch) {len(A):4d} charts | drum-free {t[0] / 60:6.1f} chart-minutes ({100 * t[0] / (t[0] + t[1]):4.1f}% of chart time), human steps there {int(t[2]):6d} | human steps a second: drum-free {t[2] / max(t[0], 1):.2f}, rest {t[3] / max(t[1], 1):.2f}"
            if held:
                for j, (n, _, _) in enumerate(models): line += f" | {n} expects per human step: drum-free {t[4 + 2 * j] / max(t[2], 1):.2f}, rest {t[5 + 2 * j] / max(t[3], 1):.2f}"
            print(line, flush=True)
