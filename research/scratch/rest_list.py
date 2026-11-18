"""Which charts hold the long rests. For each tag, every chart on the test cuts whose longest stretch without a step
(between its first and last step) is over 10 s: song, level, where, how long; plus the count of rests over 6 s and 8 s.
  python research/scratch/rest_list.py tag [tag ...]      (runs/eval_<tag>_test; CPU only)"""
import sys, pickle, pathlib, numpy as np; SPLIT = __import__("os").environ.get("SPLIT", "test")      # SPLIT=val: the validation songs
sys.path.insert(0, "src")
from place import usable
from preview import chart_json
songs = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == SPLIT and usable(s) and s["style"] == "ddr_ac"}
for tag in sys.argv[1:]:
    d = pathlib.Path(f"runs/eval_{tag}_{SPLIT}"); n = 0; over = {6: 0, 8: 0, 10: 0}; lines = []
    for sid, s in songs.items():
        sm = next((d / sid).glob("*.sm"), None) if (d / sid).exists() else None
        if sm is None: continue
        for c in chart_json(sm)["charts"]:
            t = np.unique(np.round([x[0] for x in c["notes"]], 2))
            if len(t) < 2: continue
            g = np.diff(t); i = int(g.argmax()); n += 1
            for k in over: over[k] += g.max() > k
            if g.max() > 10: lines.append(f"    {s['title'][:28]:28s} level {c.get('meter', c.get('level', '?')):>2} | {g.max():5.1f} s without a step from {t[i]:6.1f} s (chart runs {t[0]:.0f}-{t[-1]:.0f} s)")
    print(f"{tag}: {n} charts; longest rest over 6 s {over[6]}, over 8 s {over[8]}, over 10 s {over[10]}"); print("\n".join(lines))
