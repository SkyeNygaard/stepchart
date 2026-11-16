"""The measures that hear the song and stamina in seconds, human against ours, for several whole-pipeline test runs:
python fit_cmp.py <tag> [tag ...]   (runs/endtoend_test_<tag>.json)"""
import json, sys, numpy as np
KEYS = ["steps on an audible sound start, %", "steps per 10 s follow the song's intensity (-1..1)", "steps per 10 s: spread (std / mean)",
        "longest run of steps under 0.17 s apart, steps", "most steps in any 8 s", "longest rest, beats", "rests of 2+ beats, per 100 beats"]
G = (("all", range(5)), ("Beginner-Easy", (0, 1)), ("Medium", (2,)), ("Hard-Challenge", (3, 4)))
for tag in sys.argv[1:]:
    rows = json.load(open(f"runs/endtoend_test_{tag}.json"))["charts"]; print(f"\n{tag}: {len(rows)} charts, overlap {np.mean([r['f20'] for r in rows]):.3f}, steps written per human step {np.median([r['n_gen'] / max(r['n_human'], 1) for r in rows]):.2f}")
    for k in KEYS:
        if k not in rows[0]["critic"]["gen"]: continue
        v = lambda w, sl, f: f([r["critic"][w].get(k, np.nan) for r in rows if r["slot"] in sl])
        print(f"  {k[:52]:52s} " + " | ".join(f"{n} {v('human', sl, np.nanmean):.2f} -> {v('gen', sl, np.nanmean):.2f} (typical {v('human', sl, np.nanmedian):.2f} -> {v('gen', sl, np.nanmedian):.2f})" for n, sl in G))
    if "longest run of steps under 0.17 s apart, steps" in rows[0]["critic"]["gen"]:
        k = "longest run of steps under 0.17 s apart, steps"; h = np.array([r["critic"]["human"][k] for r in rows if r["slot"] >= 3]); g = np.array([r["critic"]["gen"][k] for r in rows if r["slot"] >= 3])
        print(f"  Hard-Challenge charts whose longest fast run is over twice the human chart's (and over 16): {np.mean((g > 2 * h) & (g > 16)):.0%}; under half: {np.mean((g < h / 2) & (h > 16)):.0%}")
