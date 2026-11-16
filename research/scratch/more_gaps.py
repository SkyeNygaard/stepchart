"""More like-for-like comparisons on kept charts that the critic does not count yet: freezes (length, what follows), jump pairs, panel use, common four-step arrow figures, endings. CPU."""
import sys, json, pathlib, collections
import numpy as np
sys.path.insert(0, "src")
from preview import chart_json
from place import index
from chart import SLOT_NAMES
import flow
root = pathlib.Path(sys.argv[1]); S = {s["id"]: s for s in index()}
PAN = "LDUR"; flip = {"L": "R", "R": "L", "D": "D", "U": "U"}; ud = {"L": "L", "R": "R", "D": "U", "U": "D"}
def canon(seq):          # a four-step figure up to left-right and up-down mirroring
    return min("".join(seq), "".join(flip[x] for x in seq), "".join(ud[x] for x in seq), "".join(ud[flip[x]] for x in seq))
R = {w: {h: dict(hold_len=[], hold_onbeat=[0, 0], pairs=collections.Counter(), panels=np.zeros(4), fig=collections.Counter(), end=np.zeros(3), n=0, steps_in_hold=[0, 0], last_gap=[]) for h in (False, True)} for w in ("human", "ours")}
for d in sorted(root.iterdir()):
    sm = next(d.glob("*.sm"), None) if d.is_dir() else None
    if sm is None or d.name not in S: continue
    s = S[d.name]; cj = chart_json(sm); bt = np.array([b[0] for b in cj["beats"]])
    for c in cj["charts"]:
        if c["name"] not in SLOT_NAMES: continue
        slot = SLOT_NAMES.index(c["name"]); hc = next((x for x in s["charts"] if x["slot"] == slot and x["meter"] == c["meter"]), None)
        if hc is None: continue
        ts, beat, state = flow.from_notes(cj, c); ends = {round(n[0], 4): n[3] for n in c["notes"] if n[3] > n[0]}
        ours_holds = [(np.interp(n[3], bt, np.arange(len(bt))) - np.interp(n[0], bt, np.arange(len(bt)))) for n in c["notes"] if n[3] > n[0]]
        dg = (hc["code"][:, None].astype(int) // (4 ** np.arange(3, -1, -1))) % 4; rows = np.flatnonzero(hc["is_step"])
        hstate = np.where(dg[rows] == 1, 1, np.where(dg[rows] == 2, 2, 0)); hbeat = np.round(hc["beat"][rows] * 48) / 48
        hh = []
        for p in range(4):
            heads = np.flatnonzero(dg[:, p] == 2); tails = np.flatnonzero(dg[:, p] == 3)
            for h in heads:
                t = tails[tails > h]
                if len(t): hh.append(float(hc["beat"][t[0]] - hc["beat"][h]))
        for w, (b_, st_, holds) in (("human", (hbeat, hstate, hh)), ("ours", (beat, state, ours_holds))):
            r = R[w][slot >= 3]; r["n"] += 1; r["hold_len"] += list(holds); n = (st_ > 0).sum(1)
            for a in np.flatnonzero((st_ == 2).any(1)): r["hold_onbeat"][0] += abs(b_[a] % 1) < 1e-3; r["hold_onbeat"][1] += 1
            for a in np.flatnonzero(n == 2): r["pairs"]["".join(PAN[p] for p in np.flatnonzero(st_[a] > 0))] += 1
            r["panels"] += (st_ > 0).sum(0); single = [PAN[int(np.argmax(x > 0))] for x in st_ if (x > 0).sum() == 1]
            for i in range(len(single) - 3): r["fig"][canon(single[i:i + 4])] += 1
            r["end"] += [n[-1] >= 2, (st_[-1] == 2).any(), 1]; r["last_gap"].append(float(b_[-1] - b_[-2]))
for hard in (False, True):
    print("\nHard-Challenge" if hard else "Beginner-Medium")
    for w in ("human", "ours"):
        r = R[w][hard]; hl = np.array(r["hold_len"]); pr = r["pairs"]; tp = max(sum(pr.values()), 1); pn = r["panels"] / r["panels"].sum()
        print(f"  {w:6s} freezes: typical length {np.median(hl):.2f} beats, a beat or shorter {np.mean(hl <= 1.01):.0%}, 4 beats or longer {np.mean(hl >= 3.99):.0%}, start on the beat {r['hold_onbeat'][0] / max(r['hold_onbeat'][1], 1):.0%}"
              f" | jump pairs: " + " ".join(f"{k} {pr[k] / tp:.0%}" for k in ("LR", "DU", "LD", "LU", "DR", "UR")) + f" | panel use L D U R: " + " ".join(f"{x:.0%}" for x in pn)
              + f" | last step is a jump {r['end'][0] / r['end'][2]:.0%}, a freeze {r['end'][1] / r['end'][2]:.0%}")
    fh, fo = R["human"][hard]["fig"], R["ours"][hard]["fig"]; th, to = sum(fh.values()), sum(fo.values())
    keys = [k for k, _ in (fh + fo).most_common(14)]
    print("  four single steps in a row, as a figure (mirror images counted together): share of all such figures, human / ours")
    print("     " + "   ".join(f"{k} {fh[k] / th:.1%}/{fo[k] / to:.1%}" for k in keys))
    print(f"     overlap of the two distributions (1 = identical): {sum(min(fh[k] / th, fo[k] / to) for k in set(fh) | set(fo)):.2f}")
