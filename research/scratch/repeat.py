"""Do repeated sections of a song help? For each bar, find the bars that sound most like it and blend their predicted
step curves (aligned on the beat grid) into its own. Tuned on validation charts, applied once to the benchmark."""
import sys, json, pickle, numpy as np
sys.path.insert(0, "src")
from place import peaks, prf, onset_frames
from chart import tempo_map, onset_strength
S = {s["id"]: s for s in pickle.load(open("data/index_v2.pkl", "rb"))}
bench = set(json.load(open("data/benchmark_test_ids.json")))
P = pickle.load(open("runs/v2/probs_typical.pkl", "rb"))
keys = [k for k in P if k[1] in S and (k[0] == "val" or k[1] in bench)]
ref = {k: onset_frames(S[k[1]], next(c for c in S[k[1]]["charts"] if c["slot"] == k[2])) for k in keys}
M = 96                                    # samples per bar
song_cache = {}
def song_bars(sid):
    """Per song: bar start times, and which other bars sound alike (cosine similarity of coarse spectrogram patches)."""
    if sid in song_cache: return song_cache[sid]
    mel = np.load(f"data/feat/{sid}.npy", mmap_mode="r"); b = np.load(f"data/beats/{sid}.npz")
    g, info = tempo_map(b["beats"], b["downbeats"], onset=onset_strength(mel))
    out = None
    if info["steady"]:
        T = len(mel) / 100
        nb = int(np.floor(float(g.beat_at(T)) / 4))
        starts = g.time_at(np.arange(nb) * 4.0); bar_len = float(g.time_at(4.0) - g.time_at(0.0))
        ok = (starts >= 0) & (starts + bar_len < T)
        starts = starts[ok]
        if len(starts) >= 8:
            m = np.asarray(mel, dtype=np.float32)
            idx = np.clip(((starts[:, None] + np.arange(32)[None] * bar_len / 32) * 100).astype(int), 0, len(m) - 1)     # 32 slices per bar
            feat = m[idx].reshape(len(starts), 32, 10, 8).mean(3).reshape(len(starts), -1)
            feat = feat - feat.mean(0); feat /= np.linalg.norm(feat, axis=1, keepdims=True) + 1e-6
            sim = feat @ feat.T; np.fill_diagonal(sim, -1)
            out = (starts, bar_len, sim)
    song_cache[sid] = out
    return out

def rescored(k, beta, tau, topk=4):
    p = P[k].astype(np.float32)
    idx, st = peaks(p, 0.03)
    sb = song_bars(k[1])
    if sb is None or beta == 0: return idx, st
    starts, bar_len, sim = sb
    t = (starts[:, None] + np.arange(M)[None] * bar_len / M) * 100
    curves = np.interp(t.ravel(), np.arange(len(p)), np.convolve(p, np.hamming(5) / np.hamming(5).sum(), "same")).reshape(len(starts), M)
    order = np.argsort(-sim, 1)[:, :topk]
    wts = np.where(np.take_along_axis(sim, order, 1) >= tau, 1.0, 0.0)
    nb = (curves[order] * wts[:, :, None]).sum(1) / np.maximum(wts.sum(1, keepdims=True), 1e-6)
    has = wts.sum(1) > 0
    bar = np.clip(np.searchsorted(starts * 100, idx, side="right") - 1, 0, len(starts) - 1)
    pos = np.clip(((idx - starts[bar] * 100) / (bar_len * 100) * M), 0, M - 1)
    inside = (idx >= starts[0] * 100) & (idx < (starts[-1] + bar_len) * 100) & has[bar]
    lo = np.floor(pos).astype(int); hi = np.minimum(lo + 1, M - 1); a = pos - lo
    nbv = nb[bar, lo] * (1 - a) + nb[bar, hi] * a
    return idx, np.where(inside, (1 - beta) * st + beta * nbv, st)

val = [k for k in keys if k[0] == "val"]; test = [k for k in keys if k[0] == "test"]
grid = np.arange(0.05, 0.8, 0.0125)
def run(beta, tau):
    cache = {k: rescored(k, beta, tau) for k in keys}
    thr = {}
    for slot in range(6):
        sub = [k for k in val if k[2] == slot]
        thr[slot] = grid[int(np.argmax([np.mean([prf(ref[k], cache[k][0][cache[k][1] >= t])[2] for k in sub]) for t in grid]))] if sub else 0.3
    f = lambda ks: float(np.mean([prf(ref[k], cache[k][0][cache[k][1] >= thr[k[2]]])[2] for k in ks]))
    return f(val), f(test)
base = run(0.0, 1.0); print(f"no blending:                 validation {base[0]:.4f}   benchmark {base[1]:.4f}")
share = np.mean([song_bars(k[1]) is not None for k in keys]); print(f"charts whose song has a steady grid (blending possible): {share:.2f}")
for tau in (0.5, 0.7, 0.85):
    for beta in (0.2, 0.4):
        v, t = run(beta, tau); print(f"similar-bar blend {beta}, bars at least {tau} alike:   validation {v:.4f}   benchmark {t:.4f}")
