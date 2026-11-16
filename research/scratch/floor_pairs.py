"""Idea 6, step 1: songs that exist in two packs (the copy the index kept, and a dropped copy) with DIFFERENT human
charts at the same difficulty. Saves floor_pairs.pkl: [(kept song record, dropped song record, slot)]."""
import sys, json, pathlib, pickle, re, collections, numpy as np
sys.path.insert(0, "src")
import index
idx = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}; bykey = {s["key"]: s for s in idx.values()}
un = lambda x: re.sub(r"[\W_]+", "", (x or "").lower()); out = []; seen = collections.Counter()
for p in sorted(pathlib.Path("data/charts").glob("*.json")):
    if p.stem in idx: continue
    d = json.loads(p.read_text()); a = bykey.get(d["key"] + "|" + un(d["title"]) + "|" + un(d["artist"]))
    if a is None or not pathlib.Path(f"data/feat/{d['id']}.npy").exists(): seen["no kept twin or no features"] += 1; continue
    if abs(a["seconds"] - d["seconds"]) > 3: seen["different length"] += 1; continue
    b = index.load(p)
    if b is None or abs(b["lag"]) > 7 or b["lag_z"] < 2.5 or abs(a["lag"]) > 7 or a["lag_z"] < 2.5: seen["badly synced copy"] += 1; continue
    for ca in a["charts"]:
        for cb in b["charts"]:
            if ca["slot"] != cb["slot"] or ca["slot"] > 4: continue
            ta, tb = ca["t"][ca["is_step"]] + a["lag"] / 100, cb["t"][cb["is_step"]] + b["lag"] / 100
            best = max(len(np.intersect1d(np.round((ta + sh) * 25), np.round(tb * 25))) for sh in np.arange(-0.2, 0.21, 0.04)) / max(len(ta), len(tb))
            if best > 0.93: seen["same chart in both packs"] += 1; continue
            out.append((a, b, ca["slot"], ca, cb, round(float(best), 2))); seen["different charts"] += 1
print(dict(seen)); print("pairs by (kept style, dropped style):", collections.Counter((a["style"], b["style"]) for a, b, *_ in out).most_common(10))
print("by difficulty:", sorted(collections.Counter(x[2] for x in out).items()), "| songs:", len({x[0]["id"] for x in out}), "| splits of the kept copy:", collections.Counter(x[0]["split"] for x in out))
print("how much the two charts share (steps at the same time):", np.percentile([x[5] for x in out], [10, 50, 90]).round(2))
pickle.dump(out, open(pathlib.Path(sys.argv[0]).with_suffix(".pkl"), "wb"))
