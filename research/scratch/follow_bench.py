"""Does a grid that follows a shifted stretch (follow.py) agree with HUMAN charts? On stored songs the timing network
never trained on (validation, test, and every song of the packs added 11-16), well synced:
  probs <device> <model>   keep the model's opinion for each song's busiest chart -> runs/follow_probs/<id>.npy
  bench                    (CPU) for several settings of the 16th-note guard: songs where the grid is moved, and the
                           human's steps (their real times) within 20 ms of our lines without -> with the move - the
                           busiest chart on 16th lines, the easiest on 8th lines, over the whole song and inside the
                           moved stretches only. If humans step on the moved sounds, "with" is higher; if they keep
                           one grid through such a stretch, it is lower.
  python research/scratch/follow_bench.py probs mps v3e ; python research/scratch/follow_bench.py bench"""
import sys, pickle, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
import chart
from kinds import NEW
from follow import follow
OUT = pathlib.Path("runs/follow_probs")
def songs():
    return [s for s in pickle.load(open("data/index.pkl", "rb")) if (s["split"] != "train" or s["pack"] in NEW) and abs(s["lag"]) <= 7 and s["lag_z"] >= 2.5
            and pathlib.Path(f"data/beats/{s['id']}.npz").exists() and pathlib.Path(f"data/feat/{s['id']}.npy").exists()]
busy = lambda s: max((c for c in s["charts"] if c["slot"] <= 4), key=lambda c: len(c["t"]), default=None)

if sys.argv[1] == "probs":
    import torch
    from place import song_inputs, STYLES
    from place3 import load_model, predict3, condition
    dev = torch.device(sys.argv[2]); model, ck = load_model(sys.argv[3], dev); OUT.mkdir(exist_ok=True); S = songs() if len(sys.argv) < 5 else songs()[::len(songs()) // int(sys.argv[4])][:int(sys.argv[4])]
    for n, s in enumerate(S):
        c = busy(s)
        if c is None or (OUT / f"{s['id']}.npy").exists(): continue
        mel, beat = song_inputs(s); pack, meter, _ = condition(s, c, "level", ck.get("level_key", "meter"))
        np.save(OUT / f"{s['id']}.npy", predict3(model, np.asarray(mel, np.float32), beat, c["slot"], STYLES[s["style"]], dev, pack, meter).astype(np.float16))
        if n % 500 == 0: print(n, "of", len(S), flush=True)
    print("kept", len(list(OUT.glob("*.npy"))), "songs")
else:
    def fit(g, s, c, per, sec=None):
        t = c["t"][c["is_step"]].astype(float) + s["lag"] / 100
        if sec is not None: t = t[np.any([(t >= a) & (t < b) for a, b in sec], 0)] if sec else t[:0]
        return float(np.mean(np.abs(g.time_at(np.round(g.beat_at(t) * per) / per) - t) < 0.02)) if len(t) >= 8 else np.nan
    S = [s for s in songs() if (OUT / f"{s['id']}.npy").exists()]; G = {}
    for s in S:
        b = np.load(f"data/beats/{s['id']}.npz")
        if len(b["beats"]) < 16: continue
        G[s["id"]] = (s, chart.tempo_map(b["beats"], b["downbeats"], onset=chart.onset_strength(np.load(f"data/feat/{s['id']}.npy", mmap_mode="r")))[0], np.load(OUT / f"{s['id']}.npy").astype(np.float32))
    print(f"{len(G)} songs the timing network never trained on")
    for e in (0.6, 0.7, 0.8, 1.0):
        R = []
        for sid, (s, g0, p) in G.items():
            g1, sec = follow(g0, p, edge=e)
            if not sec: continue
            hard, easy = busy(s), min((c for c in s["charts"] if c["slot"] <= 4), key=lambda c: len(c["t"])); win = [(x["from_s"], x["to_s"]) for x in sec]
            R.append((sid, len(sec), max(abs(x["ms"]) for x in sec), fit(g0, s, hard, 4), fit(g1, s, hard, 4), fit(g0, s, easy, 2), fit(g1, s, easy, 2), fit(g0, s, hard, 4, win), fit(g1, s, hard, 4, win), sum(b_ - a_ for a_, b_ in win)))
        if not R: print(f"guard {e}: moves nothing"); continue
        A = np.array([r[3:] for r in R], float); d = A[:, 5] - A[:, 4]; ok = ~np.isnan(d)
        print(f"guard {e}: moves the grid on {len(R)} songs ({100 * len(R) / len(G):.1f}%), {sum(r[1] for r in R)} stretches, {A[:, 6].sum() / 60:.0f} minutes | busiest chart on 16th lines {np.nanmean(A[:, 0]):.3f} -> {np.nanmean(A[:, 1]):.3f} | easiest on 8th lines {np.nanmean(A[:, 2]):.3f} -> {np.nanmean(A[:, 3]):.3f}"
              f" | INSIDE the moved stretches, busiest chart: {np.nanmean(A[ok, 4]):.3f} -> {np.nanmean(A[ok, 5]):.3f} (songs better by 0.05+: {int((d[ok] > 0.05).sum())}, worse by 0.05+: {int((d[ok] < -0.05).sum())}, of {int(ok.sum())})", flush=True)
        if e == 0.6:
            for r in sorted(R, key=lambda r: r[8] - r[7])[:6] + sorted(R, key=lambda r: r[7] - r[8])[:6]: print(f"      {r[0]} moved {r[1]} stretch(es), up to {r[2]} ms: inside {r[7]:.2f} -> {r[8]:.2f}; whole song {r[3]:.2f} -> {r[4]:.2f}")
