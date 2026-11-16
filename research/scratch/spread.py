"""Quality and variety as two numbers, the standard way for generative models (Kynkaanniemi et al. 2019; Naeem et al. 2020),
on the critic's measures of whole-pipeline test runs. Around every human chart draw the ball that reaches its 3rd nearest
human chart (in the space of the standardised measures, per difficulty group).
  inside   share of OUR charts that fall inside some human chart's ball        (do ours look like human ones)
  covered  share of HUMAN charts with one of OUR charts inside their ball      (do ours span the variety humans have)
The yardstick is human charts of OTHER songs treated the same way: songs are split in two at random, the reference is
the human charts of one half, and both "ours" and "human" are taken from the other half (20 splits).
  python spread.py <tag> [tag ...]      (runs/endtoend_test_<tag>.json)"""
import json, sys, numpy as np
from scipy.spatial.distance import cdist
G3 = (("Beginner-Easy", (0, 1)), ("Medium", (2,)), ("Hard-Challenge", (3, 4)))
def pr(ref, x, k=3):
    r = np.sort(cdist(ref, ref), 1)[:, k]; d = cdist(x, ref)
    return float((d <= r[None]).any(1).mean()), float((d.min(0) <= r).mean())
def table(rows, keys, dims=8, splits=20):
    songs = sorted({r["id"] for r in rows}); out = {}
    for name, sl in G3:
        R = [r for r in rows if r["slot"] in sl]; acc = []
        V = lambda w: np.array([[r["critic"][w].get(k, np.nan) for k in keys] for r in R], float)
        H, O = V("human"), V("gen"); sid = np.array([r["id"] for r in R])
        for s in range(splits):
            half = set(np.random.default_rng(s).permutation(songs)[: len(songs) // 2].tolist()); a = np.array([x in half for x in sid])
            ref = H[~a]; med = np.nanmedian(ref, 0); sd = np.nanstd(ref, 0) + 1e-9
            z = lambda X: np.clip((np.where(np.isnan(X), med, X) - med) / sd, -5, 5)
            u, sv, vt = np.linalg.svd(z(ref) - z(ref).mean(0), full_matrices=False); P = lambda X: (z(X) - z(ref).mean(0)) @ vt[:dims].T
            acc.append(pr(P(ref), P(H[a])) + pr(P(ref), P(O[a])))
        out[name] = np.mean(acc, 0)
    return out
if __name__ == "__main__":
    print("share inside the human range | share of the human range covered   (human charts of other songs -> ours), 8 main directions of the measures")
    for tag in sys.argv[1:]:
        rows = [r for r in json.load(open(f"runs/endtoend_test_{tag}.json"))["charts"] if r.get("critic")]
        keys = sorted(k for k in set(rows[0]["critic"]["human"]) & set(rows[0]["critic"]["gen"]) if "bars per chart" not in k and "in between" not in k)
        t = table(rows, keys); print(f"  {tag:12s} " + " | ".join(f"{n}: inside {v[0]:.2f} -> {v[2]:.2f}, covered {v[1]:.2f} -> {v[3]:.2f}" for n, v in t.items()) + f" | mean inside {np.mean([v[0] for v in t.values()]):.2f} -> {np.mean([v[2] for v in t.values()]):.2f}, covered {np.mean([v[1] for v in t.values()]):.2f} -> {np.mean([v[3] for v in t.values()]):.2f}")
