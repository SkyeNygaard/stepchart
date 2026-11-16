"""On four of Skye's own songs: which of tonight's changes flattened the charts (less difference between quiet and
loud stretches), and does a stronger "dynamics" setting bring the difference back?
Per setting and song: hardest level, and for a middle and the top chart how closely steps per 10 s follow the song's
intensity (-1..1) and how much steps per 10 s vary (std / mean). python contrast.py"""
import sys, json, shutil, pathlib, numpy as np, torch
sys.path.insert(0, "src")
from generate import make, intensity
from prep import decode, logmel
from preview import chart_json
SONGS = ["Music/Kendrick Lamar -To Pimp a Butterfly (2015) [WEB]/03. King Kunta.mp3", "Music/Kendrick Lamar -To Pimp a Butterfly (2015) [WEB]/07. Alright.mp3",
         "Music/2014 Forest Hills Drive/03 Wet Dreamz.mp3", "Music/Mountain Goats/The Mountain Goats_03_This Year.mp3"]
base = json.load(open("runs/meta.json")); old = json.load(open("runs/meta_r15.json")); out = pathlib.Path(__file__).parent / "contrast_out"
V = {"as rebuilt tonight": base, "this afternoon's settings": old, "tonight but timing model v3": dict(base, placer="v3"), "tonight but no stamina budget": {k: v for k, v in base.items() if k != "stamina"},
     "tonight but rhythm b3": dict(base, bars="b3"), "tonight, dynamics 1.5": dict(base, dynamics=1.5), "tonight, dynamics 2.0": dict(base, dynamics=2.0)}
arcs = {p: intensity(logmel(decode(p))) for p in SONGS}; W = 10
print("setting | per song (King Kunta, Alright, Wet Dreamz, This Year): hardest level; middle chart link, top chart link; top chart contrast || typical: middle link, top link, middle contrast, top contrast")
for name, meta in V.items():
    rows = []
    for p in SONGS:
        info = make(p, title="x", out=str(out), meta=meta, dev=torch.device("mps")); cj = chart_json(next(pathlib.Path(info["folder"]).glob("*.sm"))); arc = arcs[p]; T = len(arc); r = []
        for c in (cj["charts"][len(cj["charts"]) // 2], cj["charts"][-1]):
            t = np.array(sorted({n[0] for n in c["notes"]})); win = [s for s in range(0, T // 100 - W + 1, W) if s + W > t[0] and s < t[-1]]
            d = np.array([((t >= s) & (t < s + W)).sum() for s in win], float); I = np.array([arc[s * 100:(s + W) * 100].mean() for s in win]); r += [float(np.corrcoef(I, d)[0, 1]), float(d.std() / max(d.mean(), 1e-6))]
        rows.append([info["charts"][-1]["level"]] + r)
    R = np.array(rows); print(f"{name:30s} | " + "  ".join(f"L{int(x[0])}: {x[1]:+.2f}, {x[3]:+.2f}; {x[4]:.2f}" for x in R) + f" || {np.median(R[:, 1]):+.2f}, {np.median(R[:, 3]):+.2f}, {np.median(R[:, 2]):.2f}, {np.median(R[:, 4]):.2f}", flush=True)
shutil.rmtree(out, ignore_errors=True)
