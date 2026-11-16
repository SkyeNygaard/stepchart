"""Do human charts end a busy phrase with a freeze? Steps followed by a rest, split by what came before. Human DDR charts vs our library. CPU."""
import sys, pathlib, pickle, numpy as np
sys.path.insert(0, "src")
from arrows import chart_arrays
from preview import chart_json
import flow
def tally(beat, state, T):
    gap = np.diff(beat); hold = (state == 2).any(1); jump = (state > 0).sum(1) >= 2
    for i in range(1, len(beat) - 1):
        before, after = gap[i - 1], gap[i]
        kind = "ends a phrase (busy before, rest of 1.5+ beats after)" if before <= 0.5 and after >= 1.5 else "middle of a busy stretch" if before <= 0.5 and after <= 0.5 else "isolated (rests both sides)" if before >= 1.5 and after >= 1.5 else None
        if kind: T.setdefault(kind, []).append((hold[i], jump[i]))
    T.setdefault("last step of the chart", []).append((hold[-1], jump[-1])); T.setdefault("all steps", []).extend(zip(hold, jump))
H, O = {}, {}
S_ = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == "val" and s["style"] == "ddr_ac"]
for s in S_:
    for c in s["charts"]:
        if c["slot"] > 4 or c["slot"] < 1 or c["is_step"].sum() < 30: continue
        a = chart_arrays(c); tally(a["beat"], a["state"], H.setdefault(c["slot"] >= 3, {}))
for d in sorted(pathlib.Path("songs").iterdir()):
    if "(" in d.name and not d.name.endswith("(step by step)") or d.name.endswith("(step by step)"): continue
    sm = next(d.glob("*.sm"), None)
    if sm is None: continue
    cj = chart_json(sm)
    for c in cj["charts"]:
        ts, beat, state = flow.from_notes(cj, c); tally(beat, state, O.setdefault(c["meter"] >= 9, {}))
for hard in (False, True):
    print("Hard-Challenge" if hard else "Easy-Medium", "   share that are freezes | jumps      human DDR charts          ours (library)")
    for k in H[hard]:
        h = np.array(H[hard][k]); o = np.array(O[hard].get(k, [(0, 0)]))
        print(f"   {k:55s} {h[:, 0].mean():6.1%} | {h[:, 1].mean():6.1%} ({len(h):6d})   {o[:, 0].mean():6.1%} | {o[:, 1].mean():6.1%} ({len(o):6d})")
