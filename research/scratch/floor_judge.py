"""Idea 6: the old judge's finishing line. The same detector, the same measures, the same number of songs and charts
as the test benchmark - but both charts are HUMAN: the copy of a song our index kept against a different chart of
the same song and difficulty from another pack. How often does it tell the two human sources apart?
  python floor_judge.py measure    (once; writes floor_rows.pkl)      python floor_judge.py"""
import sys, pickle, pathlib, json, collections, numpy as np
here = pathlib.Path(sys.argv[0]).parent; sys.path.insert(0, "src")
if len(sys.argv) > 1 and sys.argv[1] == "measure":
    from arrows import chart_arrays, step_audio
    from flow import critique, music_fit
    from generate import audible, intensity
    P = pickle.load(open(here / "floor_pairs.pkl", "rb")); cache = {}; rows = []
    def song(s):
        if s["id"] not in cache:
            mel = np.asarray(np.load(f"data/feat/{s['id']}.npy", mmap_mode="r"), np.float32); cache[s["id"]] = (mel, audible(mel), intensity(mel))
        return cache[s["id"]]
    def measures(s, c):
        mel, heard, arc = song(s); a = chart_arrays(c); t = a["t"] + s["lag"] / 100
        return {**critique(t, a["beat"], a["state"], step_audio(mel, np.round((c["t"][c["is_step"]] + s["lag"] / 100) * 100).astype(int))), **music_fit(t, heard, arc)}
    for n, (a, b, slot, ca, cb, share) in enumerate(P):
        try: rows.append({"id": a["id"], "slot": slot, "styles": (a["style"], b["style"]), "share": share, "steady": not (ca["n_bpm_changes"] or ca["n_stops"] or cb["n_bpm_changes"] or cb["n_stops"]),
                          "bpm": (float(ca["bpm_max"]), float(cb["bpm_max"])), "critic": {"human": measures(a, ca), "gen": measures(b, cb)}})
        except Exception as e: print("skipped", a["id"], b["id"], repr(e)[:80])
        if len(cache) > 40: cache.clear()
        if n % 200 == 0: print(n, "of", len(P), flush=True)
    pickle.dump(rows, open(here / "floor_rows.pkl", "wb")); print(len(rows), "pairs measured"); sys.exit()
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
rows = pickle.load(open(here / "floor_rows.pkl", "rb")); ours = json.load(open("runs/endtoend_test_t2_seed.json"))["charts"]
keys = sorted(k for k in set(ours[0]["critic"]["human"]) & set(ours[0]["critic"]["gen"]) & set(rows[0]["critic"]["human"]) if "bars per chart" not in k and "in between" not in k)
def score(R, seed):
    X = np.array([[r["critic"][w].get(k, np.nan) for k in keys] + [r["slot"]] for r in R for w in ("human", "gen")], float); y = np.array([w == "gen" for r in R for w in ("human", "gen")])
    songs = sorted({r["id"] for r in R}); rng = np.random.default_rng(seed); fold = dict(zip(songs, rng.integers(0, 5, len(songs)))); f = np.array([fold[r["id"]] for r in R for _ in range(2)]); p = np.zeros(len(y))
    for k in range(5):
        p[f == k] = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06, max_leaf_nodes=8, l2_regularization=1.0, random_state=seed).fit(X[f != k], y[f != k]).predict_proba(X[f == k])[:, 1]
    return roc_auc_score(y, p)
def sized(R, seed, n_songs=54, n_charts=233):                     # the benchmark's size: 54 songs, 233 charts
    rng = np.random.default_rng(seed); songs = sorted({r["id"] for r in R}); pick = set(rng.permutation(songs)[:n_songs].tolist()); S = [r for r in R if r["id"] in pick]
    return [S[i] for i in rng.permutation(len(S))[:n_charts]]
print(len(keys), "measures; the benchmark for comparison: ours against human, old judge", " ".join(f"{np.mean([score(json.load(open(f'runs/endtoend_test_t2_{t}.json'))['charts'], s) for s in range(4)]):.3f}" for t in ("seed", "seed1", "seed2")))
same = lambda r: abs(r["bpm"][0] / r["bpm"][1] - 1) < 0.04
groups = {"official arcade against a fan chart of the same song": lambda r: r["styles"] == ("ddr_ac", "community"), "official arcade against the official home version": lambda r: set(r["styles"]) == {"ddr_ac", "ddr_cs"},
          "official home version against a fan chart": lambda r: r["styles"] == ("ddr_cs", "community"), "fan chart against another fan chart": lambda r: r["styles"] == ("community", "community"), "every pair": lambda r: True}
for nm, g in groups.items():
    for label, extra in (("", lambda r: True), (" - only charts that share under 80% of their steps", lambda r: r["share"] < 0.8)):
        R = [r for r in rows if g(r) and same(r) and extra(r)]; ns = len({r["id"] for r in R})
        if ns < 30: print(f"{nm}{label}: only {ns} songs, skipped"); continue
        a = [score(sized(R, s), s) for s in range(12)]; full = np.mean([score(R, s) for s in range(3)])
        print(f"{nm}{label}: {len(R)} pairs, {ns} songs | at the benchmark's size (54 songs, up to 233 charts; 12 draws): {np.mean(a):.3f}, from {np.min(a):.3f} to {np.max(a):.3f} | on all of them: {full:.3f}", flush=True)
