"""Measures the 11-19 rule tests need that the judge's 39 do not have (NOTEBOOK 11-19, "Rule tests"), ours against the
human chart of the same song and level, from the kept .sm files of src/endtoend.py runs (runs/eval_<tag>_val).
  python research/scratch/rule_measures.py <tag> [<tag> ...]      (tags as in runs/endtoend_val_t2_<tag>.json)"""
import sys, json, pickle
sys.path[:0] = ["src"]
import numpy as np
from preview import chart_json
from arrows import chart_arrays
HOLD_INSIDE = [0, 2, 3, 4, 4, 4]     # steps inside a freeze, per difficulty: the deleted freeze cap's limit, kept here as a yardstick

meta = json.load(open("runs/meta.json")); slot_of = lambda lv: int(meta["level_slots"][str(lv)])
songs = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
lv = lambda c: c.get("level", c["meter"])


def measures(rows, beat, holds, slot):
    """rows: step-row times; beat: their beats; holds: [(start beat, end beat)]; -> dict of this chart's measures."""
    frac = np.round((beat % 1) * 48).astype(int) % 48
    off = (frac != 0) if slot == 0 else (~np.isin(frac, (0, 24))) if slot == 1 else np.zeros(len(frac), bool)
    inside = [int(((beat > a + 1e-6) & (beat < b - 1e-6)).sum()) for a, b in holds]
    return dict(first=float(rows[0]), last=float(rows[-1]), early=float(rows[0] < 2.0), off=float(off.mean()) if slot < 2 else np.nan,
                over=float(np.mean([k > HOLD_INSIDE[slot] for k in inside])) if inside else np.nan, n_holds=len(inside),
                hold_len=float(np.median([b - a for a, b in holds])) if holds else np.nan)


def ours(tag):
    out = json.load(open(f"runs/endtoend_val_t2_{tag}.json"))["charts"]
    sm = {}
    for i in {r["id"] for r in out}:
        d = chart_json(next(__import__("pathlib").Path(f"runs/eval_{tag}_val/{i}").glob("*.sm")))
        bt = np.array([b[0] for b in d["beats"]])
        for c in d["charts"]:
            ts = np.array(sorted({n[0] for n in c["notes"]})); beat = np.round(np.interp(ts, bt, np.arange(len(bt))) * 48) / 48
            jumps = np.mean([len({n[1] for n in c["notes"] if n[0] == t}) > 1 for t in ts])
            b48 = lambda x: float(np.round(np.interp(x, bt, np.arange(len(bt))) * 48) / 48)        # every position we write is a whole 48th
            hl = [(b48(n[0]), b48(n[3])) for n in c["notes"] if n[3] > n[0]]
            hrow = len({n[0] for n in c["notes"] if n[3] > n[0]}) / max(len(ts), 1)
            sm[(i, c["meter"])] = dict(measures(ts, beat, hl, slot_of(c["meter"])), run=float(jumps > 0.20 or hrow > 0.15))
    return out, sm


def human(i, level):
    s = songs[i]; c = next(c for c in s["charts"] if c["slot"] < 5 and lv(c) == level); a = chart_arrays(c)
    t = a["t"] + s["lag"] / 100; st = a["state"]; ends = []
    digits = (c["code"][:, None] // (4 ** np.arange(3, -1, -1))) % 4                # as chart_arrays: 2 = freeze head, 3 = its tail
    for k in range(4):
        tails = np.flatnonzero(digits[:, k] == 3)
        for r in np.flatnonzero(digits[:, k] == 2):
            j = tails[np.searchsorted(tails, r, side="right"):][:1]
            if len(j) and c["beat"][j[0]] > c["beat"][r]:
                ends.append((float(c["beat"][r]), float(c["beat"][j[0]])))
    m = measures(t, a["beat"], ends, c["slot"])
    return dict(m, run=float(((st > 0).sum(1) > 1).mean() > 0.20 or (st == 2).any(1).mean() > 0.15))


rep = {}
for tag in sys.argv[1:]:
    rows, sm = ours(tag)
    level = lambda r: lv(next(c for c in songs[r["id"]]["charts"] if c["slot"] == r["slot"]))      # one human chart per difficulty
    keyed = [(r, sm[(r["id"], level(r))], human(r["id"], level(r))) for r in rows]
    g = lambda k, sel=lambda r: True: (np.nanmean([o[k] for r, o, h in keyed if sel(r)]), np.nanmean([h[k] for r, o, h in keyed if sel(r)]))
    st = np.median([o["first"] - h["first"] for r, o, h in keyed]); en = np.median([o["last"] - h["last"] for r, o, h in keyed])
    rep[tag] = dict(start=st, end=en, early=g("early"), off0=g("off", lambda r: r["slot"] == 0), off1=g("off", lambda r: r["slot"] == 1),
                    over=g("over"), run=g("run"), hold_len=g("hold_len"))
    f = lambda p: f"{p[0]:.3f} (human {p[1]:.3f})"
    print(f"{tag}: start {st:+.1f} s, end {en:+.1f} s against the human chart (medians) | step in the first 2 s {f(rep[tag]['early'])} | "
          f"off the allowed note values: Beginner {f(rep[tag]['off0'])}, Easy {f(rep[tag]['off1'])} | freezes with more steps inside than the cap "
          f"{f(rep[tag]['over'])} | charts over 20% jumps or 15% freezes {f(rep[tag]['run'])} | median freeze length, beats {f(rep[tag]['hold_len'])}", flush=True)
