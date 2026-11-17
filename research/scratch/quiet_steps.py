"""Do human charts step where the music is near-silent? For setting a gate on sound starts in quiet passages (Wesley's
Theory: 12 steps over a quiet intro). Per song: the mix level (mean log-mel, 0.5 s smoothed, dB-like) against the song's
median level; a frame is "quiet at X" when it is more than X dB below. Reports, over human charts of one split, the share
of frames quiet at X and the share of human steps there; with a run name, the same for our charts of the test songs.
  python research/scratch/quiet_steps.py [split, default val] [eval run dir, e.g. runs/eval_grows0_test]"""
import sys, pickle, pathlib, numpy as np
sys.path.insert(0, "src")
from place import usable, FPS
from preview import chart_json

split = sys.argv[1] if len(sys.argv) > 1 else "val"; ours = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None
XS = (10, 15, 20, 25)
songs = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == split and usable(s) and s["style"] == "ddr_ac"]
fr_n = np.zeros(len(XS)); fr_all = 0; hs = np.zeros(len(XS)); h_all = 0; os_ = np.zeros(len(XS)); o_all = 0; songs_hit = np.zeros(len(XS))
for s in songs:
    f = pathlib.Path(f"data/feat/{s['id']}.npy")
    if not f.exists(): continue
    mel = np.asarray(np.load(f, mmap_mode="r"), np.float32); T = len(mel)
    lvl = np.convolve(mel.mean(1), np.ones(50) / 50, "same") * 10 / np.log(10); below = np.median(lvl) - lvl
    q = np.stack([below > x for x in XS])                                   # [X, T]
    fr_n += q.sum(1); fr_all += T
    for c in s["charts"]:
        if c["slot"] > 4: continue
        t = np.clip(np.round((c["t"][c["is_step"]] + s["lag"] / 100) * FPS).astype(int), 0, T - 1)
        hs += q[:, t].sum(1); h_all += len(t)
    songs_hit += q.any(1)
    if ours is not None:
        sm = next((ours / s["id"]).glob("*.sm"), None) if (ours / s["id"]).exists() else None
        if sm is None: continue
        for c in chart_json(sm)["charts"]:
            t = np.clip(np.round(np.unique([n[0] for n in c["notes"]]) * FPS).astype(int), 0, T - 1)
            os_ += q[:, t].sum(1); o_all += len(t)
print(f"{split}: {len(songs)} songs, {h_all} human steps" + (f", {o_all} of ours ({ours})" if ours else ""))
for i, x in enumerate(XS):
    print(f"  more than {x:2d} dB below the song's typical level: {100 * fr_n[i] / fr_all:5.2f}% of the music, on {int(songs_hit[i])} songs; "
          f"human steps there {100 * hs[i] / max(h_all, 1):5.2f}%" + (f"; ours {100 * os_[i] / max(o_all, 1):5.2f}%" if ours else ""))
