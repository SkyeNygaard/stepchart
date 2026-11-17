"""Which "earlier half bar that is most alike" should the rhythm network be pointed at? Today: the one whose timing-model
opinion and loudness rises look most alike (bars.twin_bars, likeness 0.5 or more, any earlier half bar two or more back).
Candidates, from the sound itself (80 bands x 16 slices of a bar, as play_measures.py):
  bar    the same half of the earlier whole bar (two or more back) that sounds most alike
  half   the earlier half bar of the same half (first / second), two or more bars back, that sounds most alike (8 slices)
On human validation charts: how often is a half bar's rhythm exactly that of the half bar it is pointed at - over all half
bars, and over the most-alike 58% (today's pointer exists for about that share). A better pointer = a higher rate.
  python research/scratch/twin_pointer.py [charts=300]"""
import sys, pickle, numpy as np
sys.path.insert(0, "src")
import bars

def sound_twins(mel, edges, b0, n):
    """edges: seconds of every half-bar line from unit 0 to unit n (n + 1 values). -> (twin, alike) per unit for 'bar' and 'half'."""
    T = len(mel); fr = np.clip(np.round(np.asarray(edges) * 100).astype(int), 0, T - 1)
    half = np.array([mel[np.linspace(fr[u], max(fr[u + 1], fr[u] + 8) - 1, 8).astype(int).clip(0, T - 1)].ravel() for u in range(n)], np.float32)
    par = (b0 + np.arange(n)) % 2                                # 0 = first half of its bar
    def norm(d): d = d - d.mean(0); return d / (np.linalg.norm(d, axis=1, keepdims=True) + 1e-9)
    out = {}
    # whole bars: units (u, u + 1) with par[u] == 0
    starts = [u for u in range(n - 1) if par[u] == 0]; d = norm(np.array([np.concatenate([half[u], half[u + 1]]) for u in starts])) if len(starts) > 2 else None
    tw, al = np.full(n, -1), np.zeros(n, np.float32)
    if d is not None:
        sim = d @ d.T
        for i in range(2, len(starts)):
            j = int(sim[i, :i - 1].argmax())
            for h in (0, 1): tw[starts[i] + h], al[starts[i] + h] = starts[j] + h, sim[i, j]
    out["bar"] = (tw, al)
    tw, al = np.full(n, -1), np.zeros(n, np.float32)
    for p in (0, 1):
        idx = np.flatnonzero(par == p)
        if len(idx) > 2:
            d = norm(half[idx]); sim = d @ d.T
            for i in range(2, len(idx)):
                j = int(sim[i, :i - 1].argmax()); tw[idx[i]], al[idx[i]] = idx[j], sim[i, j]
    out["half"] = (tw, al)
    return out

def edges_of(s, c, b0, n):
    """Seconds of the half-bar lines of units 0..n of a prepared row (unit u = beats 2 (b0 + u) .. 2 (b0 + u) + 2 of chart c)."""
    t, b = np.asarray(c["t"]) + s["lag"] / 100, np.asarray(c["beat"]); k = np.r_[True, np.diff(b) > 0]
    x = 2.0 * (b0 + np.arange(n + 1)); sec = np.interp(x, b[k], t[k])
    spb = (t[k][-1] - t[k][0]) / max(b[k][-1] - b[k][0], 1e-6)   # beyond the chart's first and last note: carry the tempo on
    return np.where(x < b[k][0], t[k][0] - (b[k][0] - x) * spb, np.where(x > b[k][-1], t[k][-1] + (x - b[k][-1]) * spb, sec))

if __name__ == "__main__":
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    index = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
    rows = [r for r in pickle.load(open("data/bars24hx/val.pkl", "rb")) if np.mean(r["pat"] >= 0) > 0.9 and len(r["pat"]) >= 32 and not r.get("dd")]
    rows = [rows[i] for i in np.random.default_rng(0).permutation(len(rows))[:limit]]
    BANDS = ((1, 5), (6, 9), (10, 13), (14, 19)); band = lambda lv: next((i for i, (a, b) in enumerate(BANDS) if a <= lv <= b), 3)
    res = {k: [[] for _ in BANDS] for k in ("today", "bar all", "bar top 58%", "half all", "half top 58%")}; mels = {}
    for r in rows:
        s = index[r["song"]]; cs = [c for c in s["charts"] if c["slot"] == r["slot"] and c["is_step"].sum() >= 16 and not c["n_stops"]]
        c = next((c for c in cs if c.get("level", c["meter"]) == r["meter"]), cs[0]); n = len(r["pat"]); pat = np.asarray(r["pat"])
        if r["song"] not in mels: mels[r["song"]] = np.asarray(np.load(f"data/feat/{r['song']}.npy", mmap_mode="r"), np.float32)
        tw, al = bars.twin_bars(r["feats"][..., :3]); ok = tw >= 0
        res["today"][band(r["meter"])].append(float((pat[ok] == pat[np.maximum(tw, 0)][ok]).mean()) if ok.any() else np.nan)
        for kind, (tw, al) in sound_twins(mels[r["song"]], edges_of(s, c, r["b0"], n), r["b0"], n).items():
            ok = tw >= 0; same = pat == pat[np.maximum(tw, 0)]
            res[kind + " all"][band(r["meter"])].append(float(same[ok].mean())); top = ok & (al >= np.quantile(al[ok], 0.42))
            res[kind + " top 58%"][band(r["meter"])].append(float(same[top].mean()))
    print(f"{len(rows)} human validation charts: a half bar's rhythm is exactly that of the half bar it is pointed at, levels 1-5 / 6-9 / 10-13 / 14+")
    for k, v in res.items():
        print(f"  {k:13s} " + " / ".join(f"{100 * np.nanmean(x):3.0f}%" for x in v))
