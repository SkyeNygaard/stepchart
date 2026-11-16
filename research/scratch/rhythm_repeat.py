"""When a bar sounds like an earlier bar, does the chart use the same rhythm again? Human vs timing model alone vs memory chooser. Test charts."""
import sys, json, pickle, numpy as np
sys.path.insert(0, "src")
from place import onset_frames, peaks
from arrows import step_audio
from rhythm import beat_axis
S = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
P = pickle.load(open("runs/v3/probs_level.pkl", "rb")); thr = {int(k): v for k, v in json.load(open("runs/v3/bench_level.json"))["thresholds"].items()}
variants = {name: pickle.load(open(path, "rb")) for name, path in (a.split("=") for a in sys.argv[1:])}
res = {}; cache = {}
for k in sorted(next(iter(variants.values()))):
    s = S[k[1]]; c = next(c for c in s["charts"] if c["slot"] == k[2]); p = P[k].astype(np.float32); T = len(p)
    if k[1] not in cache:
        b = np.load(f"data/beats/{k[1]}.npz"); to_beat, to_frame = beat_axis(b["beats"], T)
        d0 = to_beat(b["downbeats"][0] * 100) if len(b["downbeats"]) else 0.0
        nb = int((to_beat(T) - d0) // 4)
        fr = np.clip(np.round(to_frame(d0 + np.arange(nb * 16) / 4)).astype(int), 0, T - 1)          # every 16th of every bar
        a = step_audio(np.load(f"data/feat/{k[1]}.npy", mmap_mode="r"), fr); a = (a - a.mean(0)) / (a.std(0) + 1e-6)
        v = a.reshape(nb, -1); v = v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9); sim = v @ v.T
        best = np.full(nb, -1); bs = np.zeros(nb)
        for i in range(2, nb):
            j = int(sim[i, :i - 1].argmax()); best[i], bs[i] = j, sim[i, j]
        cache = {k[1]: (to_beat, d0, nb, best, bs)}
    to_beat, d0, nb, best, bs = cache[k[1]]
    sets = {"human": onset_frames(s, c), "timing model alone": peaks(p, thr[k[2]])[0], **{n: v[k] for n, v in variants.items()}}
    for name, fr in sets.items():
        bp = to_beat(fr) - d0; bar = np.floor(bp / 4).astype(int); pos = np.round((bp - bar * 4) * 12).astype(int)
        sig = {}
        for b_, q in zip(bar, pos):
            sig.setdefault(int(b_), set()).add(int(q))
        like = [(sig.get(i) == sig.get(int(best[i]))) for i in range(2, nb) if bs[i] >= 0.6 and len(sig.get(i, ())) >= 3]
        unlike = [(sig.get(i) == sig.get(int(best[i]))) for i in range(2, nb) if bs[i] < 0.3 and len(sig.get(i, ())) >= 3]
        g = "Beginner-Medium" if k[2] < 3 else "Hard-Challenge"
        if like: res.setdefault((g, name), []).append((np.mean(like), np.mean(unlike) if unlike else np.nan, len(like)))
for (g, name), rows in sorted(res.items()):
    r = np.array(rows, float)
    print(f"{g:16s} {name:22s}: bar sounds like an earlier bar -> same rhythm again in {r[:, 0].mean():.1%} of bars; unlike any earlier bar: {np.nanmean(r[:, 1]):.1%}   ({len(r)} charts, {r[:, 2].mean():.0f} such bars each)")
