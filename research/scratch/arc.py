"""Do human charts follow a song's loudness arc more than the timing model expects? Validation charts, 4-bar sections. CPU.
Per chart: correlation across sections between (steps in the section) and (how loud the mix is there), for the human
chart and for the timing model's expected step count; and whether loudness adds anything once the model's expectation is known."""
import sys, pickle, numpy as np
sys.path.insert(0, "src")
import bars
S = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
va = [r for r in pickle.load(open(f"{bars.DATA}/val.pkl", "rb")) if np.mean(r["pat"] >= 0) > 0.9 and len(r["pat"]) >= 24]
out = {}; resid = []
for r in va:
    s = S[r["song"]]; c = next((c for c in s["charts"] if c["slot"] == r["slot"]), None)
    if c is None: continue
    mel = np.load(f"data/feat/{s['id']}.npy", mmap_mode="r"); T = len(mel); n = len(r["pat"])
    gb = 4 * r["b0"] + np.arange(n + 1) * 4.0; spb = 60 / c["bpm_max"]; rb, rt = c["beat"], c["t"]
    t = np.interp(gb, rb, rt); t = np.where(gb < rb[0], rt[0] - (rb[0] - gb) * spb, np.where(gb > rb[-1], rt[-1] + (gb - rb[-1]) * spb, t))
    fr = np.clip(np.round(t * 100).astype(int) + s["lag"], 0, T - 1)
    loud = np.array([float(np.asarray(mel[a:b], np.float32).mean()) if b > a else np.nan for a, b in zip(fr[:-1], fr[1:])])
    nh = bars.pop(np.maximum(r["pat"], 0)).astype(float); lo = r["feats"][:, ::3, 0].astype(np.float32); ne = (1 / (1 + np.exp(-lo))).sum(1)
    k = n // 4; sec = lambda x: x[:4 * k].reshape(k, 4).sum(1)
    H, E, L = sec(nh), sec(ne), sec(loud) / 4
    if k < 8 or H.std() == 0 or E.std() == 0 or np.isnan(L).any() or L.std() == 0: continue
    z = lambda x: (x - x.mean()) / x.std()
    cHL, cEL, cHE = np.corrcoef(H, L)[0, 1], np.corrcoef(E, L)[0, 1], np.corrcoef(H, E)[0, 1]
    b = np.linalg.lstsq(np.c_[z(E), z(L), np.ones(k)], z(H), rcond=None)[0]                 # human density from the model's expectation and loudness
    out.setdefault(min(r["slot"], 3) if r["slot"] < 4 else 4, []).append((cHL, cEL, cHE, b[0], b[1], H.std() / H.mean(), E.std() / E.mean(), L.std()))
print("4-bar sections. Per difficulty, averages over charts:")
print("              charts | human density follows loudness | model's expectation follows loudness | human follows model | weight on model, on loudness (both known) | contrast between sections (std/mean): human, model")
for sl, name in ((0, "Beginner"), (1, "Easy"), (2, "Medium"), (3, "Hard"), (4, "Challenge")):
    if sl in out:
        A = np.array(out[sl]); print(f"  {name:10s} {len(A):6d} | {A[:, 0].mean():+.2f} | {A[:, 1].mean():+.2f} | {A[:, 2].mean():+.2f} | {A[:, 3].mean():+.2f}, {A[:, 4].mean():+.2f} | {A[:, 5].mean():.2f}, {A[:, 6].mean():.2f}")
