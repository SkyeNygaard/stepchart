"""Write runs/meta.json: which models the generator uses and the level table it aims for.

  python src/calibrate.py <timing model> <arrow model> [rhythm chooser file]

No model is run here; everything is counted from the charts of the arcade DDR releases that use the modern 1-19 scale
(training and validation songs only):
  - which named difficulty usually carries each level (1-4 Beginner, 5-7 Easy, 8-12 Medium, 13-17 Hard, 18-19 Challenge)
  - how many steps per second a chart of each level typically has
  - how jump- and hold-heavy each difficulty's charts are on average (the arrow model is told this)
The two arrow dials were set by hand from validation charts with src/flow.py (see the constants below)."""
import json, pathlib, pickle, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np
from place import usable
from arrows import chart_arrays

MODERN = {6335, 9611, 901, 9777, 9778, 1112, 1185, 9609, 9604, 5208}     # arcade DDR releases on the modern 1-19 scale
# Arrow dials, set 2026-11-13 on 120 official validation charts (python src/flow.py 120 mps val <jack> <jump> a4):
# without them a4 hits the same panel twice in quick succession 1.6 / 4.0 times per 100 steps (easier / harder charts;
# human 1.3 / 3.0) and writes 9.3% / 8.2% jumps (human 9.8% / 9.0%); a penalty of 0.7 overshoots (0.5 / 2.2).
JACK_BIAS, JUMP_BIAS = 0.3, 0.1
# Echo rules for the arrows (arrows.echo_plan), set 2026-11-14 on validation songs in the whole pipeline: a bar that
# repeats a recent bar's rhythm mirrors it with chance 0.05 (0.10 overshot the judge's liking); a bar where the music
# returns repeats the earlier bar's arrows with chance 0.07 and mirrors them with chance 0.05.
EXTRA = {"echo_mirror": 0.05, "echo_copy": 0.07}

if __name__ == "__main__":
    placer, arrows = sys.argv[1], sys.argv[2]
    chooser = sys.argv[3] if len(sys.argv) > 3 else "runs/rhythm.pkl"
    S = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] != "test" and usable(s) and s["pack"] in MODERN]
    slots, dens, sty = {}, {}, {k: [] for k in range(5)}
    for s in S:
        for c in s["charts"]:
            if c["slot"] < 5:
                a = chart_arrays(c); sty[c["slot"]].append((a["jump_share"], a["hold_share"]))
                if 1 <= c["meter"] <= 19:
                    slots.setdefault(c["meter"], []).append(c["slot"]); dens.setdefault(c["meter"], []).append(c["nps"])
    meta = {"placer": placer, "rhythm": chooser, "arrows": arrows,
            "pack": 9604,                                          # default style: DDR A3, the largest arcade release on the modern scale
            "levels": list(range(1, 20)),
            "level_slots": {str(lv): int(np.bincount(slots[lv], minlength=5).argmax()) for lv in range(1, 20)},
            "level_nps": {str(lv): round(float(np.median(dens[lv])), 3) for lv in range(1, 20)},
            # averages, not medians: a few jump-heavy charts are part of the style, and told the median the arrow model
            # wrote 6% jumps at Hard where human charts have 8%
            "arrow_style": {str(k): [round(float(x), 4) for x in np.mean(np.array(v), 0)] for k, v in sty.items()},
            "jump_bias": JUMP_BIAS, "jack_bias": JACK_BIAS, **EXTRA}
    json.dump(meta, open("runs/meta.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in meta.items() if k != "level_nps"}))
    print("wrote runs/meta.json")
