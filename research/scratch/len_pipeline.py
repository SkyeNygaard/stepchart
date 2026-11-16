"""Freeze-length habits in whole-pipeline test charts against the human charts of the same songs and levels.
python len_pipeline.py <kept folder> [folder ...]"""
import sys, pickle, numpy as np
sys.path.insert(0, "src"); sys.path.insert(0, "/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad")
import critic
from relen import lens
rows = pickle.load(open("data/bars48/test.pkl", "rb")); H = pickle.load(open(critic.DATA / "test_human.pkl", "rb"))
def show(label, G):
    L, gap, ch = lens(G); ok = gap > -99; var = [(np.bincount(L[ch == j]).max() / (ch == j).sum(), len(set(L[ch == j]))) for j in set(ch) if (ch == j).sum() >= 6]
    cond = " | ".join(f"{nm} {np.mean(gap[ok & ((L - gap) == d)] == 0):.0%}" for d, nm in ((3, "a 16th"), (6, "half a beat"), (12, "a beat"), (24, "two beats"), (48, "four beats")))
    print(f"  {label:28s} before/on/past {np.mean(gap[ok] < 0):.0%}/{np.mean(gap[ok] == 0):.0%}/{np.mean(gap[ok] > 0):.0%} | percentiles (48ths of a bar) {' '.join(f'{v:.0f}' for v in np.percentile(L, [10, 25, 50, 75, 90]))} | "
          f"charts with 6+ freezes ({len(var)}): commonest length covers {np.mean([v[0] for v in var]):.0%}, {np.mean([v[1] for v in var]):.1f} different lengths | lasts exactly until the next step when that is away: {cond}")
for k, f in enumerate(sys.argv[1:]):
    ours = critic.folder_charts(f); lv = {(sid, m): kk for (sid, kk), (_, _, _, m, _) in ours.items()}
    idx = [i for i, r in enumerate(rows) if (r["song"], r["meter"]) in lv]
    if k == 0: show(f"human ({len(idx)} charts)", [H[i] for i in idx])
    show(f.split("/")[-1], [ours[(rows[i]["song"], lv[(rows[i]["song"], rows[i]["meter"])])][0] for i in idx])
