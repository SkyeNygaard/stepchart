"""Are slow songs too easy, and does reading them at double tempo fix it? (NOTEBOOK 11-18, "Plan: read slow songs at double
tempo"; Skye: "Slow BPM songs just are way too easy".) No human chart is needed: each chart's steps per second is divided
by the median steps per second of human arcade-DDR charts of its level (runs/meta.json level_nps), so 1.0 = as dense
as a typical human chart of that level. Songs: every usable validation song (any release) whose human chart is at a
steady tempo under 130 BPM, and every 4th one at 130 or more as a control. Levels 2, 5, 8, 11, 13, 15, 17, 19.
Also counted: the share of step rows on 32nds (an eighth of a beat that is not a quarter) and 48ths / finer.
  python research/scratch/slow_songs.py <tag> [setting=value ...]      (-> runs/slow_<tag>.json, songs in runs/slow_<tag>/)"""
import sys, os, json, pickle, pathlib, shutil
sys.path.insert(0, "src")
import numpy as np, torch, simfile
from simfile.notes import NoteData
from place import usable
from generate import make, load_placer
from arrows import load_model as load_arrows

TAG, LEVELS = sys.argv[1], [2, 5, 8, 11, 13, 15, 17, 19]
meta = json.load(open("runs/meta.json"))
for kv in sys.argv[2:]:
    k, v = kv.split("=", 1)
    try:
        meta[k] = json.loads(v)
    except ValueError:
        meta[k] = v
dev = torch.device("mps"); models = (None, load_arrows(meta["arrows"], dev))
ln = {int(k): v for k, v in meta["level_nps"].items()}
S = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == "val" and usable(s)]
S = [(s, c[0]["bpm_max"]) for s in S for c in [[c for c in s["charts"] if c["slot"] < 5]] if c and c[0]["n_bpm_changes"] == 0]
slow = [x for x in S if x[1] < 130]; S = slow + [x for x in S if x[1] >= 130][::4]
S = S[:int(os.environ.get("N", len(S)))]                          # N=2: a trial
band = lambda b: "under 100" if b < 100 else "100-130" if b < 130 else "130-160" if b < 160 else "160 up"
out = pathlib.Path(f"runs/slow_{TAG}"); shutil.rmtree(out, ignore_errors=True)
rows = []
for i, (s, hb) in enumerate(S):
    info = make(s["audio"], title=s["id"], out=out, style=s["style"], meta=meta, models=models, dev=dev, levels=LEVELS, honest=True, relabel=False, crop=0, seed=0)
    sm = simfile.open(str(next(pathlib.Path(info["folder"]).glob("*.sm"))))
    bpm = float(sm.bpms.split(",")[0].split("=")[1])
    for c in sm.charts:
        b = np.array(sorted({float(n.beat) for n in NoteData(c) if n.note_type.value in "124"}))
        if len(b) < 2:
            continue
        summ = next(x for x in info["charts"] if x["level"] == int(c.meter))
        f = b % 1.0; on = lambda k: np.abs(f * k - np.round(f * k)) < 1e-3
        rows.append({"id": s["id"], "human_bpm": hb, "our_bpm": bpm, "level": int(c.meter), "dens": summ["steps_per_second"] / ln[int(c.meter)],
                     "n32": float((on(8) & ~on(4)).mean()), "fine": float((~on(8) & ~on(6)).mean())})
    for f in pathlib.Path(info["folder"]).iterdir():
        if f.suffix not in (".sm", ".json"):
            f.unlink()                                   # keep the charts, not ~250 copies of the audio
    print(f"{i + 1}/{len(S)} {s['id']} human {hb:.0f} BPM, ours {bpm:.0f}", flush=True)
json.dump(rows, open(f"runs/slow_{TAG}.json", "w"))
print(f"{TAG}: steps per second over the level's human median (1.0 = typical), mean; 32nds / 48ths-or-finer, share of rows")
for lo, hi, nm in ((2, 11, "levels 2-11"), (13, 19, "levels 13-19")):
    for bd in ("under 100", "100-130", "130-160", "160 up"):
        r = [x for x in rows if lo <= x["level"] <= hi and band(x["human_bpm"]) == bd]
        if r:
            print(f"  {nm:12s} human tempo {bd:9s} {len(r):4d} charts: density {np.mean([x['dens'] for x in r]):.3f} | 32nds {100 * np.mean([x['n32'] for x in r]):.2f}% | 48ths+ {100 * np.mean([x['fine'] for x in r]):.2f}%")
