"""CPU checks for 'rhythm and arrows together' and for instruments, on human charts.
1. A bar as positions x kind (tap / jump / freeze start): how big is the stock, how much of validation does it cover, and do humans bring the kinds back when a rhythm repeats?
2. With separated instruments (325 validation songs): does the kind of step depend on which instrument starts a sound there? Do charts switch which instrument they follow from section to section?"""
import sys, pickle, collections, pathlib
import numpy as np
sys.path.insert(0, "src")
from place import index, usable
from packs import FANMIX
import stems_study
SL = ["Beginner", "Easy", "Medium", "Hard", "Challenge"]

def bar_kinds(c):
    """Per bar: {position (48 per bar): kind}, kind 1 tap, 2 jump, 3 freeze start (one panel); None for a bar off the 48 grid."""
    digits = (c["code"][:, None].astype(int) // (4 ** np.arange(3, -1, -1))) % 4
    rows = np.flatnonzero(c["is_step"]); tick = np.round(c["beat"][rows] * 48).astype(int); b0 = int(np.floor(c["beat"][rows].min() / 4 + 1e-6))
    out = collections.defaultdict(dict); bad = set()
    for r, tk in zip(rows, tick):
        n = int(np.isin(digits[r], (1, 2)).sum()); kind = 2 if n >= 2 else 3 if (digits[r] == 2).any() else 1
        b = tk // 192 - b0
        if tk % 4: bad.add(b)
        out[b][(tk % 192) // 4] = kind
    nb = max(out) + 1
    return [None if b in bad else tuple(sorted(out.get(b, {}).items())) for b in range(nb)], b0, rows, digits

train = collections.Counter(); val = []; rep = collections.defaultdict(lambda: [0, 0]); S = [s for s in index() if usable(s) and s.get("q", 1) > 0 and s["pack"] not in FANMIX]
for s in S:
    if s["split"] not in ("train", "val"): continue
    for c in s["charts"]:
        if c["slot"] > 4 or c["n_stops"] or c["is_step"].sum() < 16: continue
        bars, b0, _, _ = bar_kinds(c)
        for i, b in enumerate(bars):
            if b is None: continue
            if s["split"] == "train": train[b] += 1
            else: val.append((c["slot"], b))
            if len(b) >= 3 and any(k != 1 for _, k in b):               # a bar with a jump or freeze whose rhythm an earlier bar (1, 2, 4, 8 back) also has
                for d in (1, 2, 4, 8):
                    if i >= d and bars[i - d] is not None and [p for p, _ in bars[i - d]] == [p for p, _ in b]:
                        rep[c["slot"] >= 3][0] += bars[i - d] == b; rep[c["slot"] >= 3][1] += 1; break
print(f"1. distinct bars (positions x kind) in training: {len(train)}; seen 3+ times: {sum(v >= 3 for v in train.values())}")
for size in (8191, 16383, 32767):
    stock = {p for p, v in train.most_common(size) if v >= 3}
    print(f"   stock of {len(stock):5d}: covers {np.mean([b in stock for _, b in val]):.1%} of validation bars; " + ", ".join(f"{SL[k]} {np.mean([b in stock for sl, b in val if sl == k]):.0%}" for k in range(5)))
for hard, (a, n) in sorted(rep.items()):
    print(f"   {'Hard-Challenge' if hard else 'Beginner-Medium'}: a bar with a jump or freeze repeats an earlier bar's rhythm {n} times; jumps and freezes in exactly the same places {a / n:.0%}")

print("2. instruments (validation songs with separated instruments)")
T = collections.defaultdict(lambda: np.zeros(4)); blocks = []
for s in S:
    f = pathlib.Path(f"data/hear/stems/{s['id']}.npy")
    if s["split"] != "val" or not f.exists(): continue
    flags = stems_study.onset_flags(np.load(f, mmap_mode="r"))
    for c in s["charts"]:
        if c["slot"] not in (2, 3, 4) or c["n_stops"] or c["is_step"].sum() < 16: continue
        bars, b0, rows, digits = bar_kinds(c); fr = np.clip(np.round(c["t"][rows] * 100).astype(int) + s["lag"], 0, len(flags) - 1); f4 = flags[fr]
        n = np.isin(digits[rows], (1, 2)).sum(1); kind = np.where(n >= 2, 2, np.where((digits[rows] == 2).any(1), 3, 1)); onbeat = np.abs(c["beat"][rows] % 1) < 1e-3
        for name, m in (("drum hit", f4[:, 0]), ("no drum hit", ~f4[:, 0]), ("vocal sound, no drum", f4[:, 3] & ~f4[:, 0]), ("bass note", f4[:, 1]), ("other instrument only", f4[:, 2] & ~f4[:, 0] & ~f4[:, 3])):
            for ob in (True, False):
                mm = m & (onbeat == ob); T[(name, ob)] += [mm.sum(), (kind[mm] == 2).sum(), (kind[mm] == 3).sum(), 0]
        blk = (c["beat"][rows] // 32).astype(int); vo = f4[:, 3] & ~f4[:, 0]
        v = np.array([vo[blk == b].mean() for b in np.unique(blk) if (blk == b).sum() >= 12]); rng = np.random.default_rng(0); p = rng.permutation(len(vo))
        vs = np.array([vo[p][blk == b].mean() for b in np.unique(blk) if (blk == b).sum() >= 12])
        if len(v) >= 3: blocks.append((v.std(), vs.std(), v.max() - v.min(), vs.max() - vs.min(), v.mean()))
print("   step sits on ...            on the beat: steps, jumps %, freezes %   |   off the beat: steps, jumps %, freezes %")
for name in ("drum hit", "no drum hit", "vocal sound, no drum", "bass note", "other instrument only"):
    a, b = T[(name, True)], T[(name, False)]
    print(f"   {name:24s} {int(a[0]):7d}  {a[1] / a[0]:5.1%}  {a[2] / a[0]:5.1%}   |   {int(b[0]):7d}  {b[1] / b[0]:5.1%}  {b[2] / b[0]:5.1%}")
B = np.array(blocks)
print(f"   share of a chart's steps on a vocal sound with no drum hit: {B[:, 4].mean():.0%} on average; from one 8-bar section to another it varies by {B[:, 0].mean():.2f} (spread), against {B[:, 1].mean():.2f} if the same steps were dealt to sections at random; gap between a chart's most and least vocal section {B[:, 2].mean():.0%} vs {B[:, 3].mean():.0%} at random ({len(B)} charts)")
