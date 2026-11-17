"""Rests, silences and stray steps, human vs ours, on the 54 test songs (Skye, 11-16: "I don't want to go too long in silence",
"it is weird that there is randomly a note every now and then", no arrows over no music). Per chart:
  near-silence: share of steps where the mix is more than 15 dB below the song's typical level (0.5 s smoothed mean log-mel
                against its median - the same as bars.level_below);
  longest rest: the longest stretch without a step between a chart's first and last step, seconds; and the share of charts
                with a rest over 10 s;
  stray steps:  steps with no other step within 2 s before or after, per 100 steps.
  python research/scratch/rest_measures.py name=tag,tag,tag [...]     (runs/eval_<tag>_test, kept by the pipeline runs)"""
import sys, pickle, pathlib, numpy as np; SPLIT = __import__("os").environ.get("SPLIT", "test")      # SPLIT=val: the validation songs
sys.path.insert(0, "src")
from place import usable, FPS
from preview import chart_json

G = {a.split("=")[0]: a.split("=")[1].split(",") for a in sys.argv[1:]}
songs = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == SPLIT and usable(s) and s["style"] == "ddr_ac"}
quiet = {}
def q_of(sid):
    if sid not in quiet:
        m = np.asarray(np.load(f"data/feat/{sid}.npy", mmap_mode="r"), np.float32).mean(1)
        lv = np.convolve(np.pad(m, 25, "edge"), np.ones(50) / 50, "valid")[:len(m)] * 10 / np.log(10); quiet[sid] = np.median(lv) - lv > 15
    return quiet[sid]

def measures(times, q):
    t = np.unique(np.round(np.asarray(times), 2))
    if len(t) < 2: return None
    fr = np.clip(np.round(t * FPS).astype(int), 0, len(q) - 1); gap = np.diff(t)
    lone = np.r_[np.inf, gap] > 2.0; lone &= np.r_[gap, np.inf] > 2.0
    return q[fr].mean(), gap.max(), gap.max() > 10, lone.mean()

def table(rows):
    a = np.array([r for r in rows if r is not None], np.float64)
    return f"near-silence {100 * a[:, 0].mean():5.2f}% | longest rest mean {a[:, 1].mean():5.1f} s, over 10 s {100 * a[:, 2].mean():4.1f}% of charts | stray steps {100 * a[:, 3].mean():5.2f} per 100"

human = [measures(c["t"][c["is_step"]] + s["lag"] / 100, q_of(s["id"])) for s in songs.values() for c in s["charts"] if c["slot"] <= 4]
print(f"{len(songs)} test songs")
print(f"  {'human':24s} {table(human)}")
for name, tags in G.items():
    for tag in tags:
        d = pathlib.Path(f"runs/eval_{tag}_{SPLIT}"); rows = []
        for sid in songs:
            sm = next((d / sid).glob("*.sm"), None) if (d / sid).exists() else None
            if sm is None: continue
            rows += [measures([n[0] for n in c["notes"]], q_of(sid)) for c in chart_json(sm)["charts"]]
        print(f"  {name[:14] + ' ' + tag:24s} {table(rows)}")
