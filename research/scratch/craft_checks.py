"""Four cheap checks from research/craft_what_makes_a_good_chart.md, on human official charts and on our library (bar model):
air after a freeze, steps inside a freeze, where rests fall in the four-bar phrase, where jumps go. CPU."""
import sys, json, pickle, pathlib, numpy as np
sys.path.insert(0, "src")
from preview import chart_json
def measure(t, beat, state, ends, R):
    """t, beat [n]; state [n, 4] (0, 1 tap, 2 freeze start); ends [n, 4] time each freeze ends (0 if none)."""
    n = len(t); jump = (state > 0).sum(1) >= 2; hold = (state == 2).any(1)
    for i in np.flatnonzero(hold):
        e = ends[i].max(); later = t[i + 1:]
        if e > t[i] and len(later):
            nxt = later[later >= e - 1e-3]; R["air"].append(float(nxt[0] - e) if len(nxt) else np.nan); R["inside"].append(int(((later > t[i] + 1e-3) & (later < e - 1e-3)).sum())); R["len"].append(float(e - t[i]))
    gap = np.diff(beat); rest = np.flatnonzero(gap >= 2)
    R["rest_last_bar"] += [int((int(beat[i] // 4) % 4) == 3) for i in rest]                     # the rest begins in the fourth bar of a four-bar group
    R["rest_per_100"].append(100 * len(rest) / max((beat[-1] - beat[0]), 1))
    on1 = np.abs(beat % 4) < 1e-3; on16 = np.abs(beat % 16) < 1e-3; after = np.r_[False, gap >= 2]
    R["jump_group"] += jump[on16].tolist(); R["jump_bar"] += jump[on1 & ~on16].tolist(); R["jump_else"] += jump[~on1].tolist(); R["jump_after_rest"] += jump[after].tolist(); R["hold_after_rest"] += hold[after].tolist()
    R["hold_before_rest"] += hold[np.r_[gap >= 2, False]].tolist(); R["hold_all"] += hold.tolist()
new = lambda: {k: [] for k in ("air", "inside", "len", "rest_last_bar", "rest_per_100", "jump_group", "jump_bar", "jump_else", "jump_after_rest", "hold_after_rest", "hold_before_rest", "hold_all")}
band = lambda lv: 0 if lv <= 5 else 1 if lv <= 9 else 2 if lv <= 13 else 3
H, O = [new() for _ in range(4)], [new() for _ in range(4)]
same = "same" in sys.argv; lib = pathlib.Path("songs_eval" if same else "songs")      # "same": a kept test run (endtoend.py ... keep=true) against the human charts of the same songs and levels
rng = np.random.default_rng(0); S_ = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["style"] == "ddr_ac" and (s["split"] == "test") == same]
have = {json.load(open(d / "info.json"))["title"]: {c["level"] for c in json.load(open(d / "info.json"))["charts"]} for d in lib.iterdir() if (d / "info.json").exists()} if same else {}
for s in [s for s in S_ if s["id"] in have] if same else [S_[i] for i in rng.permutation(len(S_))[:500]]:
    for c in s["charts"]:
        if c["slot"] > 4 or c["is_step"].sum() < 30 or not (1 <= c["meter"] <= 19) or c["n_stops"] or same and c["meter"] not in have[s["id"]]: continue
        d = (c["code"][:, None] // (4 ** np.arange(3, -1, -1))) % 4; rows = np.flatnonzero(c["is_step"]); st = np.where(d[rows] == 2, 2, (d[rows] == 1).astype(int)); ends = np.zeros((len(rows), 4))
        for p in range(4):
            tails = np.flatnonzero(d[:, p] == 3)
            for k, r in enumerate(rows):
                if d[r, p] == 2:
                    j = tails[np.searchsorted(tails, r, side="right"):][:1]
                    if len(j): ends[k, p] = c["t"][j[0]]
        measure(c["t"][rows].astype(float), c["beat"][rows].astype(float), st, ends, H[band(c["meter"])])
human_levels = {s["id"]: {c["meter"] for c in s["charts"] if c["slot"] < 5} for s in S_} if same else {}
for dname in sorted(lib.iterdir()):
    if dname.name.endswith(")") and any(x in dname.name for x in ("(step by step)", "(drums)", "(vocals)")) or dname.name.startswith("Blind") or not (dname / "info.json").exists(): continue
    cj = chart_json(next(dname.glob("*.sm"))); bt = np.array([b[0] for b in cj["beats"]])
    for c in cj["charts"]:
        if same and c["meter"] not in human_levels.get(json.load(open(dname / "info.json"))["title"], ()): continue
        ts = np.array(sorted({n[0] for n in c["notes"]})); st = np.zeros((len(ts), 4), int); ends = np.zeros((len(ts), 4))
        for n in c["notes"]:
            i = np.searchsorted(ts, n[0]); st[i, n[1]] = 2 if n[3] > n[0] else 1; ends[i, n[1]] = n[3] if n[3] > n[0] else 0
        measure(ts, np.round(np.interp(ts, bt, np.arange(len(bt))) * 48) / 48, st, ends, O[band(c["meter"])])
m = lambda x: float(np.nanmean(x)) if len(x) else np.nan; md = lambda x: float(np.nanmedian(x)) if len(x) else np.nan
print("levels      | who   | after a freeze ends: typical s to the next step, share with under 0.15 s | freezes with a step inside | typical freeze s | rests of 2+ beats per 100 beats, share starting in bar 4 of 4 | jumps: first beat of a 4-bar group / other bar starts / elsewhere / first step after a rest | freezes: last step before a rest / first after / all steps")
for b, name in enumerate(("1-5", "6-9", "10-13", "14+")):
    for who, R in (("human", H[b]), ("ours", O[b])):
        air = np.array(R["air"], float)
        print(f"  {name:9s} | {who:5s} | {md(air):.2f} s, {np.nanmean(air < 0.15):4.0%} | {np.mean(np.array(R['inside']) > 0):4.0%} | {md(R['len']):.2f} | {m(R['rest_per_100']):4.1f}, {m(R['rest_last_bar']):4.0%} | "
              f"{m(R['jump_group']):4.0%} / {m(R['jump_bar']):4.0%} / {m(R['jump_else']):4.0%} / {m(R['jump_after_rest']):4.0%} | {m(R['hold_before_rest']):4.0%} / {m(R['hold_after_rest']):4.0%} / {m(R['hold_all']):4.1%}")
