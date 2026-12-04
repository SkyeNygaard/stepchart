"""Spam measures (NOTEBOOK 12-04, "Spam" and "f16"), per writer: charts with any step under a quarter beat after the one
before, and bursts a minute (5 or more steps inside half a second, overlapping ones merged). On the 62 arcade test songs
(seeds 0-2, beside the human chart of the same song and level) and on Skye's videos at levels 12 and 13.
  python research/scratch/spam_table.py f14 f15 f16      (runs/eval_<n>s<k>_val, runs/videos_<n>)"""
import sys, pickle, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
from preview import chart_json

WIN, K = 0.5, 5


def per_half(t):                                                   # per step: steps starting in the half second from it (a jump once)
    t = np.unique(np.asarray(t, float)); return t, np.searchsorted(t, t + WIN - 1e-6) - np.arange(len(t))


def bursts_per_min(t):
    t, n = per_half(t); out = []
    for i in np.where(n >= K)[0]:
        a, b = t[i], t[i + n[i] - 1]
        if out and a <= out[-1][1]: out[-1][1] = max(out[-1][1], b)
        else: out.append([a, b])
    return 60 * len(out) / max(t[-1] - t[0], 1)


def too_close(beats):                                              # steps under a quarter beat after the one before
    b = np.unique(np.round(np.asarray(beats, float) * 24)); return int((np.diff(b) < 6).sum())


def gen(sm, lv=None):                                              # a written chart's steps: seconds and beats, at level lv (nearest)
    d = chart_json(sm); bt = np.array([x[0] for x in d["beats"]])
    out = {c["meter"]: (t, np.interp(t, bt, np.arange(len(bt)))) for c in d["charts"] for t in [np.array([n[0] for n in c["notes"]])]}
    return out if lv is None else out[min(out, key=lambda m: abs(m - lv))]


if __name__ == "__main__":
    nets = sys.argv[1:]; songs = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}; R = {}
    for n in nets:
        for k in range(3):
            ev = pathlib.Path(f"runs/eval_{n}s{k}_val")
            if not ev.exists(): continue
            for d in sorted(ev.iterdir()):
                sm = next(d.glob("*.sm"), None)
                if sm is None or d.name not in songs: continue
                g = gen(sm)
                for c in songs[d.name]["charts"]:
                    lv = c.get("level", c["meter"])
                    if c["slot"] > 4 or lv not in g or len(g[lv][0]) < 20: continue
                    R.setdefault((n, lv), []).append((too_close(g[lv][1]) > 0, bursts_per_min(g[lv][0]), too_close(g[lv][1]), len(np.unique(g[lv][1]))))
                    if n == nets[0] and k == 0:
                        st = np.asarray(c["is_step"], bool); b = np.asarray(c["beat"], float)[st]; R.setdefault(("human", lv), []).append((too_close(b) > 0, bursts_per_min(np.asarray(c["t"], float)[st]), too_close(b), len(np.unique(b))))
    print("62 arcade test songs, seeds pooled: charts with any too-close step % | too-close steps per 1000 steps | bursts a minute (5+ steps in half a second)")
    for lo, hi in ((5, 8), (8, 13), (13, 16), (16, 20)):
        line = f"  levels {lo:2d}-{hi - 1:2d}"
        for w in ["human"] + nets:
            v = np.array([x for (ww, lv), xs in R.items() if ww == w and lo <= lv < hi for x in xs])
            line += f" | {w:6s} {100 * v[:, 0].mean():4.1f}% {1000 * v[:, 2].sum() / v[:, 3].sum():4.1f} {v[:, 1].mean():4.1f}" if len(v) else f" | {w:6s}   -"
        print(line)
    have = [n for n in nets if pathlib.Path(f"runs/videos_{n}").exists()]
    vids = sorted(set.intersection(*[{p.name for p in pathlib.Path(f"runs/videos_{n}").iterdir() if p.is_dir() and any(p.glob("*.sm"))} for n in have])) if have else []
    print(f"Skye's videos ({len(vids)} with every writer): videos with any too-close step | bursts a minute, mean")
    for lv in (12, 13):
        line = f"  level {lv}"
        for n in have:
            v = np.array([(too_close(b) > 0, bursts_per_min(t)) for s in vids for t, b in [gen(next((pathlib.Path(f"runs/videos_{n}") / s).glob("*.sm")), lv)]])
            line += f" | {n:6s} {int(v[:, 0].sum()):2d} {v[:, 1].mean():4.1f}"
        print(line)
