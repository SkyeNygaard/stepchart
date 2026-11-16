"""Capacity check for the freeze-length model (src/holdlen.py): human charts with ONLY the freeze lengths redrawn by it
(walking each chart in order, so it sees its own earlier lengths), against the same charts untouched.
  python relen.py stats [model=h1] [n=400]          hand measures: human | redrawn | our b5 charts (round 2)
  python relen.py fakes <val|train> [model=h1]      adds the redrawn charts to data/critic/<split>_fake.pkl as kind "len_<model>"
A length may not reach the next note on its own panel (the arrows are fixed here; in the generator later arrows avoid a held panel)."""
import sys, pickle, numpy as np
sys.path.insert(0, "src")
import critic, holdlen
from arrows import chart_arrays, HOLD_INSIDE, STYLES
from place3 import meter_index
def redraw(W, s, c, r, rng, temp=1.0):
    a = chart_arrays(c); beat, t, st = a["beat"], a["t"], a["state"]; n = len(beat); last = []; steps = []
    for i in range(n):
        hl = [0.0] * 4
        for p in np.flatnonzero(st[i] == 2):
            k = i + 1 + HOLD_INSIDE[c["slot"]]; room = beat[k] - beat[i] if k < n else 1e9
            nxt = np.flatnonzero(st[i + 1:, p] > 0)[:1]; room = min(room, beat[i + 1 + nxt[0]] - beat[i] - 0.24) if len(nxt) else room
            pr = holdlen.chances(W, holdlen.inputs(beat, t, i, c["slot"], meter_index(c.get("level", c["meter"])), STYLES[s["style"]], (st[i] > 0).sum() > 1, last), room)
            if temp != 1: pr = pr ** (1 / temp); pr /= pr.sum()
            hl[p] = float(holdlen.DUR_BEATS[rng.choice(40, p=pr)]); last.insert(0, (hl[p], beat[i]))
        steps.append((float(beat[i]), st[i].tolist(), hl))
    return critic.steps_grid(steps, r["b0"], len(r["pat"]))
def lens(G):
    """Per freeze: length (positions, 48 a bar), end minus next step, chart number."""
    L, gap, ch = [], [], []
    for j, g in enumerate(G):
        flat = g.reshape(-1, 4); step = np.flatnonzero(np.isin(flat, (1, 2)).any(1))
        for r, p in zip(*np.nonzero(flat == 2)):
            e = r + 1
            while e < len(flat) and flat[e, p] == 3: e += 1
            k = step[np.searchsorted(step, r + 1):][:1]; L.append(e - r); gap.append((e - k[0]) if len(k) else -99); ch.append(j)
    return np.array(L), np.array(gap), np.array(ch)
def show(label, G, slot):
    L, gap, ch = lens(G); ok = gap > -99; q = " ".join(f"{v:.0f}" for v in np.percentile(L, [10, 25, 50, 75, 90]))
    var = [(np.bincount(L[ch == j]).max() / (ch == j).sum(), len(set(L[ch == j]))) for j in set(ch) if (ch == j).sum() >= 6]
    easy = np.isin(ch, np.flatnonzero(slot < 2)) & ok
    print(f"  {label:22s} before/on/past the next step {np.mean(gap[ok] < 0):.0%}/{np.mean(gap[ok] == 0):.0%}/{np.mean(gap[ok] > 0):.0%} (Beginner-Easy {np.mean(gap[easy] < 0):.0%}/{np.mean(gap[easy] == 0):.0%}/{np.mean(gap[easy] > 0):.0%}) | length percentiles {q} | "
          f"a 16th {np.mean(L == 3):.1%}, half a beat {np.mean(L == 6):.1%}, one beat {np.mean(L == 12):.1%}, two {np.mean(L == 24):.1%}, four or more {np.mean(L >= 48):.1%} | "
          f"charts with 6+ freezes: the commonest length covers {np.mean([v[0] for v in var]):.0%} of a chart's freezes, {np.mean([v[1] for v in var]):.1f} different lengths")
    return L, gap
if __name__ == "__main__":
    a = dict(x.split("=", 1) for x in sys.argv[2:] if "=" in x); name = a.get("model", "h1"); W = dict(np.load(f"runs/{name}.npz"))
    if sys.argv[1] == "stats":
        rc = critic.rows_charts("val"); fake = pickle.load(open("data/critic/val_fake.pkl", "rb")); human = pickle.load(open("data/critic/val_human.pkl", "rb"))
        idx = np.array(sorted(fake))[np.random.default_rng(0).permutation(len(fake))[:int(a.get("n", 400))]]; slot = np.array([rc[i][0]["slot"] for i in idx])
        print(f"{len(idx)} validation charts")
        Lh, gh = show("human", [human[i] for i in idx], slot)
        for T in [float(x) for x in a.get("temp", "1").split(",")]:
            Lr, gr = show(f"redrawn by {name}" + (f" T={T:g}" if T != 1 else ""), [redraw(W, rc[i][1], rc[i][2], rc[i][0], np.random.default_rng(int(i)), T) for i in idx], slot)
        Lo, go = show("our b5 charts (round 2)", [fake[int(i)]["b5"] for i in idx], slot)
        print("  when the next step is this far away, the freeze ends exactly on it: " + " | ".join(f"{nm}: human {np.mean(gh[(Lh - gh) == d] == 0):.0%}, redrawn {np.mean(gr[(Lr - gr) == d] == 0):.0%}, ours {np.mean(go[(Lo - go) == d] == 0):.0%}" for d, nm in ((3, "a 16th"), (6, "half a beat"), (12, "a beat"), (24, "two beats"), (48, "four beats"))))
    else:
        split = sys.argv[2]; f = f"data/critic/{split}_fake.pkl"; fake = pickle.load(open(f, "rb")); rc = critic.rows_charts(split)
        for i in fake: fake[i][f"len_{name}"] = redraw(W, rc[i][1], rc[i][2], rc[i][0], np.random.default_rng(int(i)))
        pickle.dump(fake, open(f, "wb")); print(split, len(fake), "charts redrawn")
