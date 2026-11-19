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
# 2026-11-16: the same-panel penalty (0.3) is off. It had been set while freezes ran past the next step 42% of the time
# (one foot holds, the other repeats a panel); with freezes of human length (src/holdlen.py) it left 1.9 repeats per 100
# steps at Hard and up where human charts have 3.0. Without it, whole pipeline on 54 test songs: 3.5 / 0.9 (human 3.0 / 0.85).
# Echo rules for the arrows (arrows.echo_plan), set 2026-11-14 on validation songs in the whole pipeline: a bar that
# repeats a recent bar's rhythm mirrors it with chance 0.05 (0.10 overshot the judge's liking); a bar where the music
# returns repeats the earlier bar's arrows with chance 0.07 and mirrors them with chance 0.05.
# 2026-11-18 (queue98): the arrow network is a5l (python src/calibrate.py <placer> a5l): a4's size and recipe trained twice as
# long (24,000 rounds); validation 1.058 -> 1.042 nats, in the generator the judge on arrow measures 0.633 -> 0.612 and the
# whole-chart critic 0.627 -> 0.614 (three seeds, 62 validation songs). The dials below were kept. Before: runs/meta_r24.json.
# 2026-11-18 later (queue99): a6s (python src/calibrate.py <placer> a6s): width 192, 4 layers (2.0M weights against 5.1M),
# 48,000 rounds: validation 1.048, judge on arrow measures 0.589, critic 0.611 (a5l 1.042 / 0.612 / 0.614); its arrow
# calls take 43% less time (1.49 s against 2.61 s on a 5-minute song, ONNX Runtime here); 3.9 MB at 16 bits. Before: meta_r25.json.
EXTRA = {"echo_mirror": 0.05,                          # (was also "echo_copy": 0.0)  # copies of a returning bar's arrows: off (we made them twice as often as human charts)
         # Round of 2026-11-14 evening (README, Results 14). Each moves one habit of human charts to the human rate on validation and
         # test songs; a judge of the whole chart is neutral on them (better on 100 validation songs, slightly worse on 62 test songs).
         "echo_shape": [0.12, 0.5],        # chance (up to Medium, from Hard) that a repeated rhythm brings its jumps and freezes back
         "down_jump": 0.3,                 # jumps on the first beat of a bar, Hard and Challenge (0.4 until freezes got their own model)
         "bars_asks": [-1, 0, 1, 3],                    # the rhythm drafts a level chooses among by step count: asked for these levels around it (four, not eight: 11-16)
         "beats": "small0",                             # the beat tracker: Beat This!'s small checkpoint (a tenth of "final0"; more songs at the human chart's tempo, 11-16)
         # Rhythm one bar at a time (src/bars.py; README, Results 12, 13, 15). b3 is shown, bar by bar, the level written before it
         # and learned from human chart sets how a harder chart builds on an easier one (90.6% of an easier chart's steps reappear;
         # human sets 92.2%). b1 and b2 are instead rewarded per kept step ("bars_keep": 0.5, "bars_keep_fair"), which made hard
         # charts either run on in sixteenths or come out square.
         # b5 (Results 16) is b3 choosing two half-bar rhythms per bar from a stock of 719 instead of one of 6,049 whole bars:
         # hard charts less samey (four favourite rhythms fill 46.9% of bars; human 46.5%, b3 52.4%) and their fast runs
         # nearer human; about three times slower to write. "b3" brings the whole-bar model back.
         "bars": "b5",
         # 2026-11-17 (Skye: "Yes, bring it over"): the rhythm writer f6 (src/writer.py; NOTEBOOK 11-17 "f5", "f6"): one network
         # hears the song and writes every level's rhythm left to right; it replaces the bar network above and the rules around
         # it (sound-start filter, loudness push, step-count dial and drafts, stamina budget). Levels are exactly those asked
         # for, as in its tests and Skye's play sets (no renumbering by density). The settings before: runs/meta_r21.json.
         # 2026-11-18 (Skye: "Adopt the finer grid"; NOTEBOOK "Plan 6", "Results of queue100"): f9t - f6's recipe on 48 positions a
         # half bar (24 a beat: 32nds, 48ths) and told the song's tempo. It failed the pre-set slow-song rule (a cross-song measure,
         # found weak) and passed the rest: judge 0.758 (f6 0.747, limit 0.767), critic 0.603 (0.611), 32nds 0.7% of hard
         # charts' steps in 100-130 BPM songs. Writer files 16.4 MB at 16 bits (f6 12.3). Before: runs/meta_r26.json.
         "fill": "f9t",
         "relabel": False,
         # 2026-11-17 10:15 pm (Skye: "Drop it now"): where charts start and end comes from the writer's own listening layers
         # (50% sure of a step at the hardest level) instead of the timing network, which is then never run or shipped. Its
         # test (NOTEBOOK "Result: the timing network keeps its one job") was level on 62 validation songs and failed one
         # pre-set rule on Wesley's Theory, one seed; Skye chose to drop it. The settings before: runs/meta_r22.json.
         "fill_ends": "hearing",
         # 2026-11-17 11:15 pm: the arrow writer looks back 48-95 steps instead of 96-191 (queue97: the judge on arrow measures,
         # the whole-chart critic and the arrow counts all within the pre-set rules, three seeds). In a browser an arrow call
         # costs in proportion to the steps it looks back at (the kept work is copied in and out). Before: runs/meta_r23.json.
         "arrows_look": 96,
         # Round of 2026-11-15 evening (README, Results 16).
         # Freeze lengths (Results 16-18) come from their own small network, trained on human freezes only. The arrow model's
         # own length guess ended a freeze on the next step 25% of the time (human 51%); two patches on it ("hold_temp" 0.5,
         # then "hold_fit" [2, 0.45] with "hold_fit_easy" [0.3, 0.15]) each matched the rates they were set on and were each
         # recognised by a critic network 87-89% of the time, by freeze lengths alone. Those keys still work, for the earlier
         # settings kept in runs/meta_r15.json to meta_r17.json.
         "hold_model": "h1",
         # Stamina: per level 1-19, the longest run of steps under 0.17 s apart and the most steps in any 8 s that 95% of official
         # human charts of the level stay within. The bar model may not exceed them (and a chart that does is labelled a level up).
         "stamina": {"run": [2, 2, 2, 2, 2, 3, 5, 10, 13, 18, 18, 25, 39, 68, 95, 139, 161, 216, 216],
                     "per8": [17, 17, 19, 23, 27, 32, 37, 44, 49, 51, 51, 51, 54, 61, 70, 76, 87, 97, 97]}}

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
            # ... and the spread around them: per difficulty the 5th, 10th, ... 95th percentile of each share over human charts,
            # scaled so their mean is the human average (the cut loses the long tail). Each chart is asked for a share drawn
            # from these (generate.style_shares); asked for the average, charts had half the variety of human ones.
            "arrow_style_q": {str(k): [[round(float(x) * float(np.mean(np.array(v)[:, j])) / float(np.mean(np.percentile(np.array(v)[:, j], np.arange(5, 100, 5)))), 4)
                                        for x in np.percentile(np.array(v)[:, j], np.arange(5, 100, 5))] for j in (0, 1)] for k, v in sty.items()},
            **EXTRA}
    json.dump(meta, open("runs/meta.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in meta.items() if k != "level_nps"}))
    print("wrote runs/meta.json")
