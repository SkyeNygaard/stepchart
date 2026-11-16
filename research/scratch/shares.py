"""Share of steps that are jumps / start a freeze: average and spread across charts, human against ours, per whole-pipeline run.
python shares.py <tag> [tag ...]   (runs/endtoend_test_<tag>.json)"""
import json, sys, numpy as np
G = (("all", range(5)), ("Beginner-Easy", (0, 1)), ("Medium", (2,)), ("Hard-Challenge", (3, 4)))
for tag in sys.argv[1:]:
    rows = json.load(open(f"runs/endtoend_test_{tag}.json"))["charts"]; print(tag)
    for k in ("jumps", "holds"):
        v = lambda w, sl: np.array([r[w][k] for r in rows if r["slot"] in sl])
        print(f"  {k:6s} " + " | ".join(f"{n}: human {v('human', sl).mean():.3f} +- {v('human', sl).std():.3f}, ours {v('gen', sl).mean():.3f} +- {v('gen', sl).std():.3f}" for n, sl in G))
