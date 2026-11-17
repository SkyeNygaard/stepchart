"""Four yardsticks for Skye's play report of 11-16 (about 10 songs), human charts against ours on the 54 test songs:
  FREEZES ("freezes not feeling timed correctly"): of the sound that starts with the freeze (the frequency bands that got
    louder there), how much is still sounding halfway through the freeze and just before it ends - against the same
    for plain steps at the same delays; and whether another sound starts where the freeze ends (within 40 ms).
  ENTRIES ("missing a cool thing where a new music or line is added"): bars where bands get much louder than the two bars
    before and stay so (the top 8% of bars per song by that rise). In those bars against all others: a step on beat 1, a
    jump on beat 1, a freeze starting on beat 1, steps in the bar against the bar before, rhythm changed from the bar before.
  TWINS ("inconsistent behavior on similar music sections"): for every bar, the earlier bar (two or more back) that sounds
    most like it (80 bands x 16 slices of the bar, similarity 0.8 or more). Share of bars whose step rhythm is exactly its
    twin's; the same for a random earlier bar (how repetitive the chart is anyway).
  MISSED ("not having notes on some music things"): strong sound starts (loudness rise over 2 standard deviations, the
    strongest within 0.2 s) inside the charted part that have no step within 40 ms.
Human charts on their own bar lines, ours on our own (the chart file's beats), so a bar and its twin are cut alike in both;
'human-grid' as a last argument puts ours on the human bar lines instead (then a misplaced bar line counts against us). Bands: levels 1-5, 6-9, 10-13, 14+.
  python research/scratch/play_measures.py tag [tag ...]      (runs/eval_<tag>_test; tags are pooled)"""
import sys, pickle, pathlib, numpy as np; SPLIT = __import__("os").environ.get("SPLIT", "test")      # SPLIT=val: the validation songs
sys.path.insert(0, "src")
from place import usable
from preview import chart_json
import bars

songs = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == SPLIT and usable(s) and s["style"] == "ddr_ac"}
BANDS = ((1, 5), (6, 9), (10, 13), (14, 19)); band = lambda lv: next(i for i, (a, b) in enumerate(BANDS) if a <= lv <= b)
rng = np.random.default_rng(0)
GRID = "human" if "human-grid" in sys.argv else "own"; sys.argv = [a for a in sys.argv if a != "human-grid"]

def song_view(sid, ht=None, hb=None):
    """mel, onset z, a time -> beat map (the human chart's unless one is given), and per bar: is a new layer entering, its
    twin bar (or -1)."""
    s = songs[sid]; mel = np.asarray(np.load(f"data/feat/{sid}.npy", mmap_mode="r"), np.float32); T = len(mel); z = bars.onset_z(mel, T)
    hc = max((c for c in s["charts"] if c["slot"] <= 4), key=lambda c: len(c["t"])); lo, hi = hc["t"][0] + s["lag"] / 100, hc["t"][-1] + s["lag"] / 100
    if ht is None: ht, hb = np.asarray(hc["t"]) + s["lag"] / 100, np.asarray(hc["beat"])
    else: k = (ht >= lo - 2) & (ht <= hi + 2); ht, hb = ht[k], hb[k]      # the same stretch of the song as the human chart covers
    b0, b1 = int(np.ceil(hb[0] / 4)), int(np.floor(hb[-1] / 4)); edges = np.interp(np.arange(b0, b1 + 1) * 4.0, hb, ht)      # bar lines in seconds
    fr = np.clip(np.round(edges * 100).astype(int), 0, T - 1); nb = len(fr) - 1
    mean = np.array([mel[fr[i]:max(fr[i + 1], fr[i] + 1)].mean(0) for i in range(nb)])
    rise = np.zeros(nb)
    for i in range(2, nb - 1):
        rise[i] = np.maximum((mean[i] + mean[i + 1]) / 2 - (mean[i - 1] + mean[i - 2]) / 2, 0).mean()
    entry = rise >= max(np.quantile(rise, 0.92), 0.25)
    desc = np.array([mel[np.linspace(fr[i], max(fr[i + 1], fr[i] + 16) - 1, 16).astype(int).clip(0, T - 1)].ravel() for i in range(nb)])
    desc = desc - desc.mean(0); desc /= np.linalg.norm(desc, axis=1, keepdims=True) + 1e-9; sim = desc @ desc.T
    twin = np.full(nb, -1); best = np.zeros(nb)
    for i in range(2, nb):
        j = int(sim[i, :i - 1].argmax()); twin[i] = j if sim[i, j] >= 0.8 else -1; best[i] = sim[i, j]
    strong = np.flatnonzero((z > 2) & (z >= np.maximum.reduce([np.roll(z, d) for d in range(-20, 21)])))
    return dict(mel=mel, z=z, ht=ht, hb=hb, b0=b0, nb=nb, entry=entry, twin=twin, sim=best, strong=strong / 100.0, T=T)

def ring(mel, t0, t):
    """Of the bands that got louder at t0: the share of that rise still there at time t (1 = still sounding, 0 = gone)."""
    f0, f = int(round(t0 * 100)), int(round(t * 100))
    if f0 < 6 or f + 3 >= len(mel): return None
    before, after = mel[f0 - 6:f0 - 2].mean(0), mel[f0 + 2:f0 + 7].mean(0); w = np.maximum(after - before, 0)
    if w.sum() < 4: return None                                   # nothing much started here
    return float(np.clip(((mel[f - 2:f + 3].mean(0) - before) * w).sum() / ((after - before) * w).sum(), -0.5, 1.5))

def measure(v, rows, holds):
    """rows: (t, panels, has a freeze start) per step row, sorted; holds: (t0, t1). -> dict of counts for one chart."""
    t = np.array([r[0] for r in rows]); pan = np.array([r[1] for r in rows]); frz = np.array([r[2] for r in rows]); mel, z = v["mel"], v["z"]
    keep = (t >= v["ht"][0]) & (t <= v["ht"][-1]); t, pan, frz = t[keep], pan[keep], frz[keep]; out = {}
    if len(t) < 16: return None
    # freezes
    hl = [(a, b) for a, b in holds if b - a >= 0.3]
    mid = [ring(mel, a, (a + b) / 2) for a, b in hl]; end = [ring(mel, a, b - 0.05) for a, b in hl]
    taps = t[~frz]; lag = rng.choice([b - a for a, b in hl], len(taps)) if hl else []
    tap_mid = [ring(mel, a, a + d / 2) for a, d in zip(taps, lag)]
    onend = [float(z[max(int(round(b * 100)) - 4, 0):int(round(b * 100)) + 5].max() > 0.5) for a, b in hl if int(round(b * 100)) < len(z)]
    out["freeze"] = [np.nanmean([x for x in q if x is not None] or [np.nan]) for q in (mid, end, tap_mid)] + [np.mean(onend) if onend else np.nan, len(hl)]
    hb_ = np.interp([x for ab in hl for x in ab], v["ht"], v["hb"]).reshape(-1, 2); ln = hb_[:, 1] - hb_[:, 0]; ph = hb_[:, 1] % 1; ph = np.minimum(ph, 1 - ph)
    st = [float(z[max(int(round(a * 100)) - 2, 0):int(round(a * 100)) + 3].max() > 2) for a, b in hl]; whole = np.abs(ln - np.round(ln)) < 0.09
    out["freeze2"] = [np.median(ln), (ph < 0.09).mean(), (np.abs(ph - 0.5) < 0.09).mean(), (whole & (np.round(ln) >= 1)).mean(), (ln < 0.95).mean(), (ln > 4.1).mean(), np.mean(st)] if hl else [np.nan] * 7
    # bars
    b = np.round(np.interp(t, v["ht"], v["hb"]) * 12) / 12; bar = (b // 4).astype(int) - v["b0"]; pos = np.round((b % 4) * 12).astype(int)
    pat = {i: frozenset(pos[bar == i].tolist()) for i in range(v["nb"])}; one = {i: (bar == i) & (pos == 0) for i in range(v["nb"])}
    E = []
    for i in range(2, v["nb"]):
        n, p = len(pat[i]), len(pat[i - 1])
        E.append((v["entry"][i], one[i].any(), (pan[one[i]] >= 2).any(), frz[one[i]].any(), n - p, n > p, pat[i] != pat[i - 1]))
    E = np.array(E, float)
    out["entry"] = [E[E[:, 0] == k, 1:].mean(0) if (E[:, 0] == k).any() else np.full(6, np.nan) for k in (1, 0)]
    tw = [(pat[i] == pat[v["twin"][i]], pat[i] == pat[int(rng.integers(0, i - 1))]) for i in range(2, v["nb"]) if v["twin"][i] >= 0 and (pat[i] or pat[v["twin"][i]])]
    out["twin"] = np.r_[np.mean(tw, 0) if tw else np.full(2, np.nan), (v["twin"] >= 0).mean()]
    hi = [pat[i] == pat[v["twin"][i]] for i in range(2, v["nb"]) if v["twin"][i] >= 0 and v["sim"][i] >= 0.9 and (pat[i] or pat[v["twin"][i]])]
    lo = [pat[i] == pat[v["twin"][i]] for i in range(2, v["nb"]) if v["twin"][i] >= 0 and v["sim"][i] < 0.9 and (pat[i] or pat[v["twin"][i]])]
    out["twin"] = np.r_[out["twin"], np.mean(hi) if hi else np.nan, np.mean(lo) if lo else np.nan]
    s = v["strong"]; s = s[(s >= t[0]) & (s <= t[-1])]; near = np.abs(t[np.clip(np.searchsorted(t, s), 1, len(t) - 1)] - s).clip(max=1); near = np.minimum(near, np.abs(t[np.clip(np.searchsorted(t, s) - 1, 0, len(t) - 1)] - s))
    out["missed"] = float((near > 0.04).mean()) if len(s) else np.nan
    return out

def human_charts(sid):
    for c in songs[sid]["charts"]:
        if c["slot"] > 4: continue
        st = np.flatnonzero(c["is_step"]); t = np.asarray(c["t"]) + songs[sid]["lag"] / 100; code = np.asarray(c["code"]); rows, holds, open_ = [], [], {}
        for i in range(len(t)):
            d = [(int(code[i]) // 4 ** k) % 4 for k in range(4)]
            for k in range(4):
                if d[k] == 2: open_[k] = t[i]
                elif d[k] == 3 and k in open_: holds.append((open_.pop(k), t[i]))
            if c["is_step"][i]: rows.append((t[i], sum(x in (1, 2) for x in d), 2 in d))
        yield c.get("level", c["meter"]), rows, holds

def our_charts(j):
    for c in j["charts"]:
        by = {}
        for t, col, q, end in c["notes"]: by.setdefault(round(t, 3), []).append(end > t)
        yield c["meter"], [(t, len(v), any(v)) for t, v in sorted(by.items())], [(t, e) for t, col, q, e in c["notes"] if e > t]

res = {"human": [[] for _ in BANDS], "ours": [[] for _ in BANDS]}
for sid in songs:
    dirs = [pathlib.Path(f"runs/eval_{tag}_{SPLIT}/{sid}") for tag in sys.argv[1:]]; dirs = [d for d in dirs if d.exists()]
    if not dirs: continue
    v = song_view(sid)
    for lv, rows, holds in human_charts(sid):
        if not 1 <= lv <= 19: continue          # a level off the 1-19 scale (met on the validation songs): the generator writes none
        m = measure(v, rows, holds); m and res["human"][band(lv)].append(m)
    for d in dirs:
        j = chart_json(next(d.glob("*.sm"))); bt = np.array([b[0] for b in j["beats"]])
        w = v if GRID == "human" else song_view(sid, bt, np.arange(len(bt), dtype=float))      # ours on our own bar lines: a bar and its twin are cut the same way
        for lv, rows, holds in our_charts(j):
            if not 1 <= lv <= 19: continue          # a level off the 1-19 scale (met on the validation songs): the generator writes none
            m = measure(w, rows, holds); m and res["ours"][band(lv)].append(m)

avg = lambda xs: np.nanmean(np.array(xs, float), 0) if len(xs) else np.nan
print(f"tags {' '.join(sys.argv[1:])}; charts human / ours per band: " + ", ".join(f"{a}-{b}: {len(res['human'][i])} / {len(res['ours'][i])}" for i, (a, b) in enumerate(BANDS)))
print("\nFREEZES (0.3 s or longer): sound still there halfway | just before the end | plain steps at the same halfway delay | a sound starts where it ends | freezes per chart")
for i, (a, b) in enumerate(BANDS):
    print(f"  {a:2d}-{b:2d}: " + "   ".join(f"{who} {x[0]:.2f} | {x[1]:.2f} | {x[2]:.2f} | {100 * x[3]:3.0f}% | {x[4]:4.1f}" for who in ("human", "ours") for x in [avg([m['freeze'] for m in res[who][i]])]))
print("\nFREEZES, more: typical length in beats | ends on a beat | ends on an off-beat 8th | lasts a whole number of beats | under a beat | over 4 beats | starts on a strong sound")
for i, (a, b) in enumerate(BANDS):
    print(f"  {a:2d}-{b:2d}: " + "   ".join(f"{who} {x[0]:.2f} | " + " | ".join(f"{100 * y:3.0f}%" for y in x[1:]) for who in ("human", "ours") for x in [avg([m['freeze2'] for m in res[who][i]])]))
print("\nENTRIES (a new layer comes in) against other bars: step on beat 1 | jump on beat 1 | freeze starts on beat 1 | steps more than the bar before (mean) | share with more steps | rhythm differs from the bar before")
for i, (a, b) in enumerate(BANDS):
    for who in ("human", "ours"):
        e = avg([m["entry"][0] for m in res[who][i]]); o = avg([m["entry"][1] for m in res[who][i]])
        print(f"  {a:2d}-{b:2d} {who:5s}: " + " | ".join(f"{100 * e[k]:3.0f}% ({100 * o[k]:3.0f}%)" if k != 3 else f"{e[k]:+.2f} ({o[k]:+.2f})" for k in range(6)))
print("\nTWINS: bars whose rhythm is exactly that of the earlier bar that sounds most alike | of a random earlier bar | bars that have a twin | exact where the likeness is 0.9 or more | where it is 0.8-0.9")
for i, (a, b) in enumerate(BANDS):
    print(f"  {a:2d}-{b:2d}: " + "   ".join(f"{who} " + " | ".join(f"{100 * y:3.0f}%" for y in x) for who in ("human", "ours") for x in [avg([m['twin'] for m in res[who][i]])]))
print("\nMISSED: strong sound starts inside the chart with no step within 40 ms")
for i, (a, b) in enumerate(BANDS):
    print(f"  {a:2d}-{b:2d}: " + "   ".join(f"{who} {100 * avg([m['missed'] for m in res[who][i]]):3.0f}%" for who in ("human", "ours")))
