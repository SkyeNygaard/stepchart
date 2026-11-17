"""The timing network taught on the wider set of music (NOTEBOOK 11-16, 8:45 pm): v3e trained on, as v3e itself was made
(ft_drums2.Mixed: half the examples as v3 was trained, half from separated songs with the drums turned down), with
  - the packs fetched for variety in the plain half, each song drawn in proportion to its pack's automatic grade
    (quality.auto_weight: 1.5 / 1.0 / 0.5; packs graded zero are left out); every earlier song as before (1),
  - rap songs drawn RAP times as often in the plain half (they are 3% of the songs; Skye: "rapping should be stepped
    like drums"), and the rap songs that have separated parts added, once each, to the drums-down half.
Before training: the same validation songs scored with v3e (the usual list changes when songs are added, so v3e's old
number does not compare).
  python research/scratch/ft_wide.py <name> [steps=6000] [rap=3]"""
import sys, argparse, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
import torch, place3, ft_drums2
from place import index, usable
from kinds import kind, NEW

name = sys.argv[1]; steps = int(sys.argv[2]) if len(sys.argv) > 2 else 6000; RAP = int(sys.argv[3]) if len(sys.argv) > 3 else 3

class Wide(ft_drums2.Mixed):
    def __init__(self, n, quality=False, fanmix=True):
        super().__init__(n, quality, fanmix); S = index()
        w = np.array([(float(S[i].get("q", 1)) if S[i]["pack"] in NEW else 1.0) * (RAP if kind(S[i]) == "rap" and S[i].get("q", 1) > 0 else 1.0) for i in self.songs])
        self.p = w / w.sum(); self.sep = [i for i in self.sep if S[i].get("q", 1) > 0 or S[i]["pack"] not in NEW]
        new = np.array([S[i]["pack"] in NEW for i in self.songs]); rap = np.array([kind(S[i]) == "rap" for i in self.songs])
        print(f"plain half: {int((w > 0).sum())} songs, of them new {int((new & (w > 0)).sum())} ({self.p[new].sum():.0%} of draws), rap {int(rap.sum())} ({self.p[rap].sum():.0%} of draws); "
              f"drums-down half: {len(set(self.sep))} separated songs, rap {len({i for i in self.sep if kind(S[i]) == 'rap'})} ({np.mean([kind(S[i]) == 'rap' for i in self.sep]):.0%} of draws)", flush=True)

if __name__ == "__main__":
    place3.Windows3 = Wide; score = place3.score_songs; have = lambda x: pathlib.Path(f"data/beats/{x['id']}.npz").exists()
    place3.score_songs = lambda model, songs, dev, **kw: score(model, [x for x in songs if have(x)], dev, **kw)
    dev = torch.device("mps"); val = [s for s in index() if s["split"] == "val" and usable(s)][::4][:60]
    print(f"v3e on the validation songs this run will use ({len(val)}; {sum(s['pack'] in NEW for s in val)} of them new): {place3.score_songs(place3.load_model('v3e', dev)[0], val, dev):.4f}", flush=True)
    place3.train(argparse.Namespace(name=name, init="v3e", steps=steps, batch=16, lr=1e-4, eval_every=1000, quality=False, no_beats=False, no_fanmix=False))
