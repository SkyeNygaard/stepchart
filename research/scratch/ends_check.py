"""Where do charts start and end, against the human chart of the same song and level? (NOTEBOOK 11-17, "Plan: let f6
decide where charts start and end".) Kept pipeline runs (runs/eval_<tag>_<split>, src/endtoend.py keep=true): per chart,
our first step minus the human's first step, and our last step minus the human's last step, in seconds; the median, and
the share of charts 4 s or more early / late at each end.
  SPLIT=val python research/scratch/ends_check.py name=tag[,tag] ..."""
import sys, os, pickle, pathlib, numpy as np
sys.path.insert(0, "src")
from place import usable
from preview import chart_json

SPLIT = os.environ.get("SPLIT", "test")
G = {a.split("=")[0]: a.split("=")[1].split(",") for a in sys.argv[1:]}
songs = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == SPLIT and usable(s) and s["style"] == "ddr_ac"}
lv = lambda c: c.get("level", c["meter"])
for name, tags in G.items():
    d0, d1 = [], []
    for tag in tags:
        for sid, s in songs.items():
            sm = list(pathlib.Path(f"runs/eval_{tag}_{SPLIT}/{sid}").glob("*.sm"))
            if not sm:
                continue
            ours = {c["meter"]: [n[0] for n in c["notes"]] for c in chart_json(sm[0])["charts"]}
            for c in s["charts"]:
                t, h = ours.get(lv(c)), c["t"][c["is_step"]] + s["lag"] / 100
                if c["slot"] <= 4 and t and len(h):
                    d0.append(min(t) - h.min()); d1.append(max(t) - h.max())
    d0, d1 = np.array(d0), np.array(d1)
    print(f"{name:10s} {len(d0)} charts | start: median {np.median(d0):+5.1f} s, 4 s+ early {100 * (d0 <= -4).mean():4.1f}%, late {100 * (d0 >= 4).mean():4.1f}% "
          f"| end: median {np.median(d1):+5.1f} s, 4 s+ early {100 * (d1 <= -4).mean():4.1f}%, late {100 * (d1 >= 4).mean():4.1f}%")
