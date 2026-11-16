"""Like for like, on kept whole-pipeline charts (songs_eval/<song id>/): ours vs the human chart of the same song and difficulty.
Instruments -> kind of step, sections' vocal share, jumps/freezes returning with a repeated rhythm, four-bar forms. CPU only.
python kept_cmp.py [folder]"""
import sys, json, pathlib, collections
import numpy as np
sys.path.insert(0, "src")
from preview import chart_json
from place import index
from chart import SLOT_NAMES
import flow, stems_study
root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "songs_eval"); S = {s["id"]: s for s in index()}

def kinds_of(state):
    n = (state > 0).sum(1); return np.where(n >= 2, 2, np.where((state == 2).any(1), 3, 1))

def forms(beat, state, hard, F, NX):
    tick = np.round(beat * 48).astype(int); b0 = tick.min() // 192; nb = tick.max() // 192 - b0 + 1; bars = [[] for _ in range(nb)]
    for tk in tick: bars[tk // 192 - b0].append(tk % 192)
    pat = [tuple(sorted(b)) for b in bars]; groups = [tuple(pat[i:i + 4]) for i in range((-b0) % 4, nb - 3, 4)]
    for g in groups:
        if min(len(x) for x in g) >= 2:
            m = {}; F[hard]["".join(m.setdefault(x, "ABCD"[len(m)]) for x in g)] += 1
    for a, b in zip(groups[:-1], groups[1:]):
        if min(len(x) for x in a + b) >= 2: NX[hard][0] += a == b; NX[hard][1] += 1

R = {w: dict(T=collections.defaultdict(lambda: np.zeros(3)), blocks=[], rep={False: np.zeros(5), True: np.zeros(5)}, F={False: collections.Counter(), True: collections.Counter()},
            NX={False: [0, 0], True: [0, 0]}) for w in ("human", "ours")}
nsongs = nstem = 0
for d in sorted(root.iterdir()):
    sm = next(d.glob("*.sm"), None) if d.is_dir() else None
    if sm is None or d.name not in S: continue
    s = S[d.name]; cj = chart_json(sm); nsongs += 1
    f = pathlib.Path(f"data/hear/stems/{s['id']}.npy"); flags = stems_study.onset_flags(np.load(f, mmap_mode="r")) if f.exists() else None; nstem += flags is not None
    for c in cj["charts"]:
        if c["name"] not in SLOT_NAMES: continue
        slot = SLOT_NAMES.index(c["name"]); hc = next((x for x in s["charts"] if x["slot"] == slot and x["meter"] == c["meter"]), None)
        if hc is None: continue
        ts, beat, state = flow.from_notes(cj, c)
        rows = np.flatnonzero(hc["is_step"]); dg = (hc["code"][rows][:, None].astype(int) // (4 ** np.arange(3, -1, -1))) % 4
        hstate = np.where(dg == 1, 1, np.where(dg == 2, 2, 0)); ht = hc["t"][rows] + s["lag"] / 100; hbeat = np.round(hc["beat"][rows] * 48) / 48
        for w, (t_, b_, st_) in (("human", (ht, hbeat, hstate)), ("ours", (ts, beat, state))):
            r = R[w]; hard = slot >= 3; r["rep"][hard] += flow.repeats(b_, st_); forms(b_, st_, hard, r["F"], r["NX"])
            if flags is None or slot < 2: continue
            f4 = flags[np.clip(np.round(t_ * 100).astype(int), 0, len(flags) - 1)]; kind = kinds_of(st_); onbeat = np.abs(b_ % 1) < 1e-3
            for name, m in (("drum hit", f4[:, 0]), ("no drum hit", ~f4[:, 0]), ("vocal sound, no drum", f4[:, 3] & ~f4[:, 0])):
                for ob in (True, False):
                    mm = m & (onbeat == ob); r["T"][(name, ob)] += [mm.sum(), (kind[mm] == 2).sum(), (kind[mm] == 3).sum()]
            blk = (b_ // 32).astype(int); vo = f4[:, 3] & ~f4[:, 0]; v = np.array([vo[blk == b].mean() for b in np.unique(blk) if (blk == b).sum() >= 12])
            if len(v) >= 3: r["blocks"].append((v.max() - v.min(), v.mean()))
print(f"{nsongs} songs ({nstem} with separated instruments)")
print("kind of step by what sounds there (Medium and up)   on the beat: jumps, freezes | off the beat: jumps, freezes")
for name in ("drum hit", "no drum hit", "vocal sound, no drum"):
    for w in ("human", "ours"):
        a, b = R[w]["T"][(name, True)], R[w]["T"][(name, False)]
        print(f"   {name:22s} {w:6s} {a[1] / max(a[0], 1):6.1%} {a[2] / max(a[0], 1):6.1%} ({int(a[0])} steps) | {b[1] / max(b[0], 1):6.1%} {b[2] / max(b[0], 1):6.1%} ({int(b[0])})")
for w in ("human", "ours"):
    B = np.array(R[w]["blocks"]); print(f"   {w}: steps on a vocal sound with no drum hit {B[:, 1].mean():.0%}; gap between a chart's most and least vocal 8-bar section {B[:, 0].mean():.0%}")
for hard in (False, True):
    print("Hard-Challenge" if hard else "Beginner-Medium")
    for w in ("human", "ours"):
        r = R[w]; n, same, mirror, marked, shape = r["rep"][hard]; F = r["F"][hard]; t = max(sum(F.values()), 1)
        print(f"   {w:6s} when a rhythm repeats: identical arrows {same / max(n, 1):5.1%}, mirrored {mirror / max(n, 1):5.1%}, jumps and freezes on the same steps {shape / max(marked, 1):5.1%} | forms: "
              + "  ".join(f"{k} {F[k] / t:.1%}" for k in ("AAAA", "ABAB", "ABCD", "AAAB")) + f" | next group identical {r['NX'][hard][0] / max(r['NX'][hard][1], 1):.1%}")
