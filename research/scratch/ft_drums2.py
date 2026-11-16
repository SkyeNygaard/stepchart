"""Teach the timing model not to lean on the drums: continue training v3 with the drums turned down in half the examples
(training songs separated into parts by src/hear.py stems mps train 0/8), the human chart unchanged as the answer.
  python ft_drums.py [steps]   -> runs/v3e/best.pt"""
import sys, math, argparse, pathlib
import numpy as np
sys.path.insert(0, "src"); sys.path.insert(0, str(pathlib.Path(__file__).parent))
import place3
from place import index, usable, song_inputs, onset_frames, STYLES, WIN, NBEAT, NPOS, MEL_MEAN
from place3 import Windows3, soft_target, meter_index, PACK_INDEX
from drumless import without


class Mixed(Windows3):
    """Half the examples as v3 was trained; half from separated songs with the drums turned down (all the way half the time)."""
    def __init__(self, n, quality=False, fanmix=True):
        super().__init__(n, quality, fanmix)
        ok = np.array([pathlib.Path(f"data/beats/{index()[i]['id']}.npz").exists() for i in self.songs])     # some songs were never beat-tracked
        self.songs = [i for i, k in zip(self.songs, ok) if k]; self.p = self.p[ok] / self.p[ok].sum()
        self.sep = [i for i, s in enumerate(index()) if s["split"] == "train" and usable(s) and pathlib.Path(f"data/hear/stems/{s['id']}.npy").exists() and pathlib.Path(f"data/beats/{s['id']}.npz").exists()]
        print(len(self.sep), "separated songs to learn from", flush=True)

    def __getitem__(self, i):
        rng = np.random.default_rng()
        if rng.random() < 0.5:
            return super().__getitem__(i)
        s = index()[self.sep[rng.integers(len(self.sep))]]; c = s["charts"][rng.integers(len(s["charts"]))]
        mel, beat = song_inputs(s); T = mel.shape[0]; a = int(rng.integers(0, max(T - WIN, 0) + 1)); n = min(WIN, T - a)
        st = np.load(f"data/hear/stems/{s['id']}.npy", mmap_mode="r")[a:a + n]
        m = np.full((WIN, 80), math.log(1e-4), dtype=np.float32); b = np.zeros((WIN, NBEAT + NPOS), dtype=np.float32)
        m[:n] = without(mel[a:a + n], st, 0, 1.0 if rng.random() < 0.5 else rng.uniform(0, 1)); b[:n] = beat[a:a + n]
        m[:n] += rng.uniform(-0.7, 0.7); f0 = rng.integers(0, 72); m[:, f0:f0 + rng.integers(0, 9)] = MEL_MEAN
        y = soft_target(onset_frames(s, c), a, n); y_any = soft_target(np.unique(np.concatenate([onset_frames(s, x) for x in s["charts"]])), a, n)
        w = np.zeros(WIN, dtype=np.float32); w[:n] = 1; u = rng.random()
        give_pack, give_meter, told = (0, 0, 0) if u < 0.25 else (1, 1, 0) if u < 0.55 else (1, 1, 1) if u < 0.8 else tuple(rng.integers(0, 2, 3))
        return (m, b, c["slot"], STYLES[s["style"]], PACK_INDEX.get(s["pack"], 0) * give_pack, meter_index(c.get(self.level_key, c["meter"])) * give_meter,
                np.float32(math.log(c["nps"])), np.float32(told), np.stack([y, y_any]), w)


if __name__ == "__main__":
    place3.Windows3 = Mixed
    score = place3.score_songs                                    # the closing self-test: skip songs that were never beat-tracked
    place3.score_songs = lambda model, songs, dev, **kw: score(model, [x for x in songs if pathlib.Path(f"data/beats/{x['id']}.npz").exists()], dev, **kw)
    steps = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    place3.train(argparse.Namespace(name="v3e", init="v3", steps=steps, batch=16, lr=1e-4, eval_every=1000, quality=False, no_beats=False, no_fanmix=False))
