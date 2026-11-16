"""Does a generated chart follow the song's intensity? python arc_song.py <song folder> <audio> [window seconds]"""
import sys, json, pathlib, numpy as np
sys.path.insert(0, "src")
from preview import chart_json
from prep import decode, logmel
from generate import intensity
import hashlib
folder, audio = sys.argv[1], pathlib.Path(sys.argv[2]); W = int(sys.argv[3]) if len(sys.argv) > 3 else 10
st_ = audio.stat(); kept = pathlib.Path("data/hear/own") / (hashlib.sha1(f"{audio.resolve()}|{st_.st_size}|{st_.st_mtime_ns}".encode()).hexdigest()[:16] + ".npy")
mel = logmel(decode(audio)); arc = intensity(mel, np.load(kept) if kept.exists() else None); T = len(arc)
d = chart_json(next(pathlib.Path(folder).glob("*.sm"))); ch = d["charts"]; pick = [ch[i] for i in sorted({0, len(ch) // 3, 2 * len(ch) // 3, len(ch) - 1})]
ts = [np.array(sorted({n[0] for n in c["notes"]})) for c in pick]; first, last = min(t[0] for t in ts), max(t[-1] for t in ts)
print(f"{folder.split('/')[-1]}: {W} s at a time - song intensity (standard deviations) | steps per second at levels " + ", ".join(str(c["meter"]) for c in pick))
rows = []
for s in range(0, T // 100 - W + 1, W):
    r = [arc[s * 100:(s + W) * 100].mean()] + [((t >= s) & (t < s + W)).sum() / W for t in ts]; rows.append(r)
    print(f"  {s // 60}:{s % 60:02d}  {r[0]:+5.2f} {'#' * int(round(4 * (r[0] + 2))):16s} | " + "  ".join(f"{x:4.1f}" for x in r[1:]))
R = np.array(rows); inside = [i for i, s in enumerate(range(0, T // 100 - W + 1, W)) if s + W > first and s < last]; R = R[inside]
print("  how closely density follows intensity (-1..1): " + ", ".join(f"level {c['meter']}: {np.corrcoef(R[:, 0], R[:, j + 1])[0, 1]:+.2f}" for j, c in enumerate(pick))
      + " | contrast between windows (std/mean): " + ", ".join(f"{R[:, j + 1].std() / R[:, j + 1].mean():.2f}" for j in range(len(pick))))
