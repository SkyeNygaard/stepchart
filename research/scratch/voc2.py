"""Is the 'vocals' part of each library song a real vocal? Loudness of each separated part (median, 90th percentile). CPU."""
import sys, json, pathlib, hashlib, numpy as np
files = {}
for line in open("data/my_picks.tsv"):
    p = pathlib.Path(line.rstrip("\n").split("\t")[0])
    if p.exists(): files[p.name] = p
for p in pathlib.Path("data/demo_audio").rglob("*"):
    if p.suffix.lower() in (".mp3", ".ogg", ".wav", ".flac", ".m4a"): files[p.name] = p
rows = []
for name, p in sorted(files.items()):
    st_ = p.stat(); kept = pathlib.Path("data/hear/own") / (hashlib.sha1(f"{p.resolve()}|{st_.st_size}|{st_.st_mtime_ns}".encode()).hexdigest()[:16] + ".npy")
    if not kept.exists(): continue
    st = np.load(kept).astype(np.float32); L = np.stack([st[:, 22 * k + 20] for k in range(4)], 1)
    sm = lambda x, n: np.convolve(np.pad(x, n // 2, "edge"), np.ones(n) / n, "valid")[:len(x)]
    d, v = sm(L[:, 0], 200), sm(L[:, 3], 200); sung = (v > np.median(L[:, 3]) - 0.2) & (v > 1.8)
    w = sm(np.clip((np.median(d) - d - 0.25) / 0.25, 0, 1) * sung, 100) > 0.5
    rows.append((np.median(L[:, 3]), name, np.median(L, 0), np.percentile(L, 90, 0), w.mean() * len(w) / 100))
print("song | median loudness drums, bass, other, vocals | 90th percentile | seconds flagged as carried by the vocal")
for r in sorted(rows):
    print(f"  {r[1][:38]:38s} | " + " ".join(f"{x:5.2f}" for x in r[2]) + " | " + " ".join(f"{x:5.2f}" for x in r[3]) + f" | {r[4]:5.1f}")
