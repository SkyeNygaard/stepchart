"""The first BIG packs were unpacked before fetch_more.py told src/fetch.py their style, so their .done files and the song
records src/prep.py made from them say "unknown". Set both to "community" (safe to run again).
  python research/scratch/fix_big_style.py"""
import sys, json, glob, pathlib
sys.path[:0] = ["src", "research/scratch"]
import fetch_more as F
n = m = 0
for pid in F.BIG:
    d = pathlib.Path(f"data/raw/{pid}/.done")
    if d.exists() and d.read_text() != "community": d.write_text("community"); n += 1
    for f in glob.glob(f"data/charts/{pid}_*.json"):
        rec = json.load(open(f))
        if rec["style"] != "community": rec["style"] = "community"; json.dump(rec, open(f, "w")); m += 1
print(f"style set to community: {n} packs, {m} song records")
bad = sorted({json.load(open(f))["style"] for f in glob.glob("data/charts/*.json")} - {"ddr_ac", "ddr_cs", "itg", "community"})
print("styles left that no model knows:", bad or "none")
