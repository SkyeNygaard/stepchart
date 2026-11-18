"""Which note values do charts use - 4ths, 8ths, 12ths, 16ths, 24ths, 32nds, 48ths, 64ths? Human charts of the songs of a
kept pipeline run against ours (Skye 11-17: "I am not seeing any 24ths or 48ths in the generated charts either").
Each step by its place in the beat (a 24th: a sixth of a beat that is not a third or a half; a 48th: a twelfth that is
not a sixth or a quarter; a 32nd: an eighth that is not a quarter; a 64th: a sixteenth that is not an eighth).
  SPLIT=val python research/scratch/quant_mix.py <tag>       (runs/eval_<tag>_<split>)"""
import sys, os, pickle, pathlib, numpy as np, simfile
sys.path.insert(0, "src")
from place import usable
from simfile.notes import NoteData

SPLIT, TAG = os.environ.get("SPLIT", "test"), sys.argv[1]
KINDS = [("4th", 1), ("8th", 2), ("12th", 3), ("16th", 4), ("24th", 6), ("32nd", 8), ("48th", 12), ("64th", 16)]
def kind(b):
    f = np.asarray(b, np.float64) % 1.0; out = np.full(len(f), len(KINDS))
    for i, (_, k) in reversed(list(enumerate(KINDS))):
        out[np.abs(f * k - np.round(f * k)) < 1e-3] = i
    return out
songs = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == SPLIT and usable(s) and s["style"] == "ddr_ac"}
H, G = {g: np.zeros(len(KINDS) + 1) for g in range(3)}, {g: np.zeros(len(KINDS) + 1) for g in range(3)}
grp = lambda slot: 0 if slot <= 2 else 1 if slot == 3 else 2
for sid, s in songs.items():
    sm = list(pathlib.Path(f"runs/eval_{TAG}_{SPLIT}/{sid}").glob("*.sm"))
    if not sm:
        continue
    ours = {}
    for c in simfile.open(str(sm[0])).charts:
        ours[int(c.meter)] = sorted({float(n.beat) for n in NoteData(c) if n.note_type.value in "124"})
    for c in s["charts"]:
        lv = c.get("level", c["meter"])
        if c["slot"] > 4 or lv not in ours:
            continue
        H[grp(c["slot"])] += np.bincount(kind(np.unique(np.asarray(c["beat"], np.float64)[c["is_step"]])), minlength=len(KINDS) + 1)
        G[grp(c["slot"])] += np.bincount(kind(ours[lv]), minlength=len(KINDS) + 1)
names = [k for k, _ in KINDS] + ["finer"]
print(f"{TAG}: share of step rows by note value, human -> ours (the same songs and levels)")
for g, nm in enumerate(("up to Medium", "Hard", "Challenge")):
    h, o = H[g] / H[g].sum(), G[g] / G[g].sum()
    print(f"  {nm:12s} " + " | ".join(f"{n} {100 * a:.2f} -> {100 * b:.2f}" for n, a, b in zip(names, h, o)))
