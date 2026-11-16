"""Levels 1-5: for every freeze, (its length, the distance to the next step) in beats - human test charts against a kept test run.
python easy_air.py <folder of kept charts>"""
import sys, json, pickle, pathlib, collections, numpy as np
sys.path.insert(0, "src")
from preview import chart_json
from arrows import chart_arrays, dur_beats
lib = pathlib.Path(sys.argv[1]); C = {"human": collections.Counter(), "ours": collections.Counter()}; N = {"human": 0, "ours": 0}
have = {json.load(open(d / "info.json"))["title"]: {c["level"] for c in json.load(open(d / "info.json"))["charts"]} for d in lib.iterdir() if (d / "info.json").exists()}
S = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["style"] == "ddr_ac" and s["split"] == "test" and s["id"] in have]
hl = {}
for s in S:
    for c in s["charts"]:
        if c["slot"] > 4 or c["is_step"].sum() < 30 or c["n_stops"] or not 1 <= c["meter"] <= 5 or c["meter"] not in have[s["id"]]: continue
        hl.setdefault(s["id"], set()).add(c["meter"]); a = chart_arrays(c); N["human"] += 1
        for i in np.flatnonzero((a["state"] == 2).any(1)):
            if i + 1 < len(a["beat"]): C["human"][(float(max(dur_beats(int(d)) for d in a["dur"][i] if d >= 0)), round(float(a["beat"][i + 1] - a["beat"][i]) * 4) / 4)] += 1
for d in sorted(lib.iterdir()):
    if not (d / "info.json").exists(): continue
    cj = chart_json(next(d.glob("*.sm"))); bt = np.array([b[0] for b in cj["beats"]]); title = json.load(open(d / "info.json"))["title"]
    for c in cj["charts"]:
        if c["meter"] not in hl.get(title, ()): continue
        N["ours"] += 1; ts = np.array(sorted({n[0] for n in c["notes"]})); tb = lambda t: np.interp(t, bt, np.arange(len(bt)))
        for n in c["notes"]:
            i = np.searchsorted(ts, n[0])
            if n[3] > n[0] and i + 1 < len(ts): C["ours"][(round(float(tb(n[3]) - tb(n[0])) * 4) / 4, round(float(tb(ts[i + 1]) - tb(ts[i])) * 4) / 4)] += 1
for who in C:
    tot = sum(C[who].values()); on = sum(v for (L, g), v in C[who].items() if abs(L - g) < 0.01); past = sum(v for (L, g), v in C[who].items() if L > g + 0.01)
    print(f"{who}: {N[who]} charts, {tot} freezes ({tot / max(N[who], 1):.1f} a chart); ends before / on / past the next step {1 - (on + past) / tot:.0%} / {on / tot:.0%} / {past / tot:.0%}")
    print("   commonest (length, distance to next step) in beats: " + ", ".join(f"({L:g}, {g:g}) {v / tot:.0%}" for (L, g), v in C[who].most_common(9)))
    print("   of those ending on the next step, by distance: " + ", ".join(f"{g:g} beats {v / tot:.1%}" for g, v in sorted(collections.Counter({g: sum(v for (L, gg), v in C[who].items() if abs(L - gg) < 0.01 and gg == g) for g in {gg for (_, gg) in C[who]}}).items(), key=lambda kv: -kv[1])[:6]))
