"""Check 1: human bars by the finest grid they need. Check 2: where sound starts fall within the beat in the library songs."""
import sys, json, pathlib, collections
import numpy as np
sys.path.insert(0, "src")
from place import index, usable
from packs import FANMIX
SL = ["Beginner", "Easy", "Medium", "Hard", "Challenge"]
kind = collections.defaultdict(collections.Counter); pats = {"train": collections.Counter(), "val": []}
for s in index():
    if not usable(s) or s.get("q", 1) <= 0 or s["pack"] in FANMIX or s["split"] not in ("train", "val"): continue
    for c in s["charts"]:
        if c["slot"] > 4 or c["n_stops"] or c["is_step"].sum() < 16: continue
        tick = np.round(c["beat"][c["is_step"]] * 48).astype(int); bars = collections.defaultdict(list)
        for tk in tick: bars[tk // 192].append(tk % 192)
        for b, tks in bars.items():
            tks = np.array(tks); k = "sixteenths only" if not (tks % 12).any() else "needs triplet grid (48 per bar)" if not (tks % 4).any() else "finer still (32nds, 64ths)"
            kind[c["slot"]][k] += 1
            if k != "finer still (32nds, 64ths)":
                p = int(sum(1 << int(t // 4) for t in set(tks.tolist())))
                if s["split"] == "train": pats["train"][p] += 1
                else: pats["val"].append((c["slot"], p, k))
print("human bars by the finest grid they need (train + validation):")
for k in range(5):
    n = sum(kind[k].values()); print(f"  {SL[k]:10s} {n:7d} bars  " + "  ".join(f"{name}: {kind[k][name] / n:.1%}" for name in ("sixteenths only", "needs triplet grid (48 per bar)", "finer still (32nds, 64ths)")))
tr = pats["train"]; print(f"distinct bar rhythms on the 48 grid in training: {len(tr)}; seen 3+ times: {sum(v >= 3 for v in tr.values())}")
for size in (4095, 8191, 16383):
    stock = {p for p, v in tr.most_common(size) if v >= 3}
    cov = lambda rows: np.mean([p in stock for _, p, _ in rows]) if rows else float("nan")
    va = pats["val"]; trip = [r for r in va if r[2].startswith("needs")]
    print(f"  stock of {len(stock):5d}: covers {cov(va):.1%} of validation bars on the 48 grid; of the triplet ones {cov(trip):.1%} ({len(trip)} bars); Hard {cov([r for r in va if r[0] == 3]):.1%}, Challenge {cov([r for r in va if r[0] == 4]):.1%}")
