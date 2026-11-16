"""Teach the timing model not to lean on the drums: continue training v3 with the drums turned down in half the examples,
the human chart unchanged as the answer. v3 alone finds the human's steps at 0.790 with drums and 0.732 with the drums
really removed from the audio; v3e 0.790 and 0.761 (README, Results 16).
  python src/hear.py stems mps train     separate the training songs into drums / bass / other / vocals (data/hear/stems)
  python src/drumdrop.py [steps=4000]    -> runs/v3e/best.pt
The drums are turned down inside the spectrogram (`without`), not in the audio: a stand-in that flatters a model trained
on it by about 0.02, so test on real drum-free audio."""
import sys, math, argparse, pathlib
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import place3
from place import index, usable, song_inputs, onset_frames, STYLES, WIN, NBEAT, NPOS, MEL_MEAN
from place3 import Windows3, soft_target, meter_index, PACK_INDEX


def keep_share(st, T, part=0):
    """[T, 80]: how much of each band's loudness is left when one part (0 drums, 3 vocals) is taken out (st: hear.stems)."""
    B = np.stack([3 * st[:, k * 22:k * 22 + 20].astype(np.float32) - 4 for k in range(4)]); pw = np.exp(2 * B)
    share = np.sqrt(np.delete(pw, part, 0).sum(0) / (pw.sum(0) + 1e-9)); share = np.repeat(share, 4, 1)
    return np.concatenate([share, np.repeat(share[-1:], max(T - len(share), 0), 0)])[:T]


def without(mel, st, part=0, amount=1.0):
    """The log-mel spectrogram with one separated part turned down by `amount` (1 = all the way)."""
    g = 1 - amount * (1 - keep_share(st, len(mel), part))
    return np.log(np.maximum(np.exp(np.asarray(mel, np.float32)) - 1e-4, 0) * g + 1e-4).astype(np.float32)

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


def demo():
    st = np.zeros((50, 88), np.float32); st[:, :20] = 2.0; st[:, 22:42] = st[:, 44:64] = st[:, 66:86] = 1.0     # drums three units louder than each other part
    mel = np.zeros((50, 80), np.float32)
    assert np.allclose(without(mel, st, 0, 0.0), mel, atol=1e-3) and (without(mel, st, 0) < -1).all() and (without(mel, st, 3) > -0.1).all()
    print("drumdrop.py self-check passed")


if __name__ == "__main__" and sys.argv[1:] == ["check"]:
    demo()
elif __name__ == "__main__":
    place3.Windows3 = Mixed
    score = place3.score_songs                                    # the closing self-test: skip songs that were never beat-tracked
    place3.score_songs = lambda model, songs, dev, **kw: score(model, [x for x in songs if pathlib.Path(f"data/beats/{x['id']}.npz").exists()], dev, **kw)
    steps = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
    place3.train(argparse.Namespace(name="v3e", init="v3", steps=steps, batch=16, lr=1e-4, eval_every=1000, quality=False, no_beats=False, no_fanmix=False))
