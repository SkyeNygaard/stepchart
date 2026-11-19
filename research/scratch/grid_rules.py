"""Tempo-grid rule tests (NOTEBOOK, 11-19 evening). Each rule of chart.tempo_map switched off in turn on the 542
confident-sync validation songs (beats from the shipped tracker, data/beats_small0); each grid measured against the
human charts' steps.
  python research/scratch/grid_rules.py check   # tm() below with nothing off == chart.tempo_map on every song
  python research/scratch/grid_rules.py run     # every arm -> runs/grid_rules.json and a table
tm() is chart.tempo_map copied with one switch per rule, so the shipped code is not touched."""
import sys, json, pickle, pathlib, functools, numpy as np
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, "src")
import chart
from chart import Grid, comb_fit, refine, steady_from_audio, on_sixteenths, jumped, onset_strength, GRID_SHIFT, DOUBLE_BELOW

SONGS = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == "val" and abs(s["lag"]) <= 7 and s["lag_z"] >= 2.5]
ARMS = {"2 bar marks not moved to the nearest beat": dict(raw_downs=True), "3 no 10.6 ms shift": dict(shift=0.0),
        "5 no tempo scan": dict(off={"scan"}), "6 no round tempo": dict(off={"round"}), "7 no doubling of slow songs": dict(double_below=0.0),
        "8+13 no wandering grid": dict(steady_share=0.0), "9 no centring on the beats": dict(off={"centre"}),
        "10 no slide onto the audio": dict(off={"refine"}), "11a bar start not voted": dict(off={"vote"}),
        "11b no 12 beats past the end": dict(off={"tail"}), "12 no beat-jump": dict(off={"jump"}), "14 no second opinion": dict(off={"second"})}


def vote(downbeats, t_line, period, k0):
    return int(np.bincount((np.round((downbeats - t_line) / period) - k0).astype(int) % 4, minlength=4).argmax())


def tm(beats, downbeats, steady_share=0.6, tol=0.035, shift=GRID_SHIFT, double_below=DOUBLE_BELOW, onset=None, margin=0.0, off=()):
    beats = np.asarray(beats, float) + shift
    downbeats = np.asarray(downbeats, float) + shift
    if len(beats) < 8:
        return Grid([0.0, 8.0], [0.0, 4.0]), {"steady": True, "bpm": 120.0, "on_grid_share": 0.0, "bar_phase": 0, "no_beats_found": True}
    d = np.diff(beats); med = float(np.median(d))
    normal = d[np.abs(d - med) < 0.1 * med]
    coarse = float(normal.mean()) if len(normal) else med
    if "scan" in off:                                                     # rule 5
        period, top = coarse, comb_fit(beats, coarse)[0]
    else:
        cands = coarse * np.linspace(0.97, 1.03, 1201)
        score = np.array([comb_fit(beats, p)[0] for p in cands]); best = int(score.argmax()); period, top = float(cands[best]), score[best]
    if "round" not in off:                                                # rule 6
        for round_to in (1.0, 0.5):
            cand = round(60 / period / round_to) * round_to
            if abs(cand - 60 / period) < 0.25 and comb_fit(beats, 60 / cand)[0] >= top - 0.01:
                period = 60 / cand
                break
    doubled = 60 / period < double_below                                  # rule 7
    if doubled:
        period /= 2
    agree, t_line = comb_fit(beats, period)
    k = np.round((beats - t_line) / period)
    on_grid = np.abs(beats - (t_line + k * period)) < tol
    tail = 0 if "tail" in off else 12                                     # rule 11b
    o = None if onset is None else np.asarray(onset, dtype=np.float32)
    if on_grid.mean() >= steady_share:                                    # rule 8
        if "centre" not in off and on_grid.any():                         # rule 9 (any(): only the 8+13 arm can have none)
            t_line += float(np.mean((beats - (t_line + k * period))[on_grid]))
        k0 = k.min()
        if o is not None and "refine" not in off:                         # rule 10
            new_anchor, period = refine(o / (o.std() + 1e-6), t_line + k0 * period, period)
            t_line = new_anchor - k0 * period
        phase = vote(downbeats, t_line, period, k0) if len(downbeats) and "vote" not in off else 0     # rule 11a
        t0 = t_line + (k0 - (4 - phase) % 4) * period
        last = float(k.max() - k0) + tail
        g, info = Grid([0.0, last], [t0, t0 + last * period]), {"steady": True, "bpm": round(60 / period, 3), "on_grid_share": float(on_grid.mean()), "bar_phase": phase, "doubled": doubled}
        return (g, info) if o is None or "jump" in off else jumped(g, (o - o.mean()) / (o.std() + 1e-6), t0, period, info)   # rule 12
    # rule 13: wandering - number the beats as tracked, pin the grid to the tracked beat at every bar start
    k = np.concatenate([[0], np.cumsum(np.maximum(np.round(d / coarse), 1))])
    doubled = 60 / coarse < double_below
    if doubled:
        k, coarse = 2 * k, coarse / 2
    if len(downbeats) and "vote" not in off:
        near = k[np.abs(beats[None, :] - downbeats[:, None]).argmin(1)].astype(int)
        phase = int(np.bincount(near % 4, minlength=4).argmax())
    else:
        phase = 0
    k = k + (4 - phase) % 4
    sm = np.convolve(np.pad(beats, 1, "edge"), [0.25, 0.5, 0.25], "valid")
    sm[0], sm[-1] = beats[0], beats[-1]
    sel = np.flatnonzero((k % 4 == 0) | (np.arange(len(k)) == len(k) - 1))
    ab, at = k[sel], sm[sel]
    if ab[0] > 0:
        at = np.concatenate([[at[0] - ab[0] * (at[1] - at[0]) / (ab[1] - ab[0])], at]); ab = np.concatenate([[0.0], ab])
    g = Grid(ab, at)
    if o is not None and "second" not in off:                             # rule 14
        z = (o - o.mean()) / (o.std() + 1e-6)
        cand = steady_from_audio(z, beats)
        if cand:
            t_line, period = cand
            d_audio = 60 / period < double_below
            if d_audio:
                period /= 2
            if on_sixteenths(z, Grid([0.0, 4.0], [t_line, t_line + 4 * period])) >= on_sixteenths(z, g) + margin:
                kk = np.round((beats - t_line) / period); k0 = kk.min()
                ph = vote(downbeats, t_line, period, k0) if len(downbeats) and "vote" not in off else 0
                t0 = t_line + (k0 - (4 - ph) % 4) * period; last = float(kk.max() - k0) + tail
                g2, info = Grid([0.0, last], [t0, t0 + last * period]), {"steady": True, "bpm": round(60 / period, 3), "on_grid_share": float(on_grid.mean()), "bar_phase": ph, "steady_from": "audio", "doubled": d_audio}
                return (g2, info) if "jump" in off else jumped(g2, z, t0, period, info)
    return g, {"steady": False, "bpm": round(60 / coarse, 3), "on_grid_share": float(on_grid.mean()), "bar_phase": phase, "tempo_changes": len(g.bpms) - 1, "doubled": doubled}


def peaks(x):
    """beats.track_steps's peak picking (a closure there), on the stored logits."""
    x = x.astype(np.float32)
    mx = np.lib.stride_tricks.sliding_window_view(np.pad(x, 3, constant_values=-np.inf), 7).max(1)
    out, p, c = [], None, 1
    for q in np.flatnonzero((x == mx) & (x > 0)):
        if p is not None and q - p <= 1:
            c += 1; p += (q - p) / c
        else:
            if p is not None:
                out.append(p)
            p, c = float(q), 1
    return np.array(out + ([p] if p is not None else [])) / 50


def snap(beats, downs):
    return np.unique(beats[np.abs(beats[None, :] - downs[:, None]).argmin(1)]) if len(beats) and len(downs) else downs


def measures(g, s):
    """(a) busiest chart's steps within 20 ms of our 16th lines, (b) easiest chart's within 20 ms of our 8th lines,
    (c) share of the busiest chart's bar-start steps on our bar starts, (d) our tempo / the human's (one-tempo songs)."""
    busy, easy = max(s["charts"], key=lambda c: len(c["t"])), min(s["charts"], key=lambda c: len(c["t"]))
    fit = lambda c, per: (lambda t: float(np.mean(np.abs(g.time_at(np.round(g.beat_at(t) * per) / per) - t) < 0.02)))(c["t"].astype(float) + s["lag"] / 100)
    t = busy["t"].astype(float) + s["lag"] / 100; bar = np.abs(busy["beat"] % 4) < 1e-3
    b = g.beat_at(t[bar]); bars = float(np.mean(np.abs(b - 4 * np.round(b / 4)) < 0.25)) if bar.any() else np.nan
    c0 = s["charts"][0]; ratio = np.nan
    if not c0["n_bpm_changes"] and not c0["n_stops"]:
        p_h, t0 = np.polyfit(c0["beat"].astype(float), c0["t"].astype(float) + s["lag"] / 100, 1)
        a, z = float(c0["t"][0]), float(c0["t"][-1])
        if z - a > 10:
            ratio = float((g.beat_at(z) - g.beat_at(a)) / (z - a) * p_h)
    return [fit(busy, 4), fit(easy, 2), bars, ratio]


def same_grid(g1, g2, secs):
    T = np.arange(0, secs, 0.05)
    return float(np.abs(g1.beat_at(T) - g2.beat_at(T)).max()) < 1e-3


def one(s, mode):
    z = np.load(f"data/beats_small0/{s['id']}.npz")
    onset = onset_strength(np.load(f"data/feat/{s['id']}.npy", mmap_mode="r"))
    if mode == "check":
        g1, i1 = chart.tempo_map(z["beats"], z["downbeats"], onset=onset); g2, i2 = tm(z["beats"], z["downbeats"], onset=onset)
        return s["id"], bool(np.array_equal(g1.b, g2.b) and np.array_equal(g1.t, g2.t) and i1 == i2)
    base, binfo = tm(z["beats"], z["downbeats"], onset=onset)
    out = {"base": measures(base, s), "steady": bool(binfo["steady"]), "jump": "jump" in binfo, "audio": binfo.get("steady_from") == "audio", "doubled": bool(binfo["doubled"])}
    for name, kw in ARMS.items():
        kw = dict(kw)
        if kw.pop("raw_downs", False):                                    # rule 2: both sides from the stored logits
            L = z["logits"]; bt, dn = peaks(L[:, 0]), peaks(L[:, 1])
            on, _ = tm(bt, snap(bt, dn), onset=onset); g, _ = tm(bt, dn, onset=onset)
            out[name] = (measures(on, s), measures(g, s), not same_grid(on, g, s["seconds"]))
        else:
            g, _ = tm(z["beats"], z["downbeats"], onset=onset, **kw)
            out[name] = (out["base"], measures(g, s), not same_grid(base, g, s["seconds"]))
    return s["id"], out


def table(R, ids, label):
    print(f"\n{label}: {len(ids)} songs")
    print(f"{'rule switched off':44s} {'changes':>7s} {'(a) 16ths':>15s} {'(b) 8ths easy':>15s} {'bars right':>13s} {'tempo same':>13s} {'harmed':>6s} {'helped':>6s} verdict")
    verdicts = {}
    for name in ARMS:
        on = np.array([R[i][name][0] for i in ids], float); off = np.array([R[i][name][1] for i in ids], float); ch = np.array([R[i][name][2] for i in ids])
        da, db = off[:, 0] - on[:, 0], off[:, 1] - on[:, 1]
        bw = (on[:, 2] > 0.5) & (off[:, 2] <= 0.5); bb = (on[:, 2] <= 0.5) & (off[:, 2] > 0.5)
        sm = lambda r: np.abs(r - 1) < 0.02
        tw = sm(on[:, 3]) & ~sm(off[:, 3]); tb = ~sm(on[:, 3]) & sm(off[:, 3])
        harmed = int(((da <= -0.05) | (db <= -0.05) | bw | tw).sum()); helped = int(((da >= 0.05) | (db >= 0.05) | bb | tb).sum())
        ma, mb = 100 * da.mean(), 100 * db.mean()
        if not ch.any() or (harmed <= helped and ma >= -0.5 and mb >= -0.5):
            v = "delete"
        elif harmed > helped + 2 * np.sqrt(harmed + helped) or ma < -1 or mb < -1:
            v = "keep"
        else:
            v = "mixed"
        verdicts[name] = dict(changes=int(ch.sum()), a=[float(on[:, 0].mean()), float(off[:, 0].mean())], b=[float(on[:, 1].mean()), float(off[:, 1].mean())],
                              bars=[float(np.nanmean(on[:, 2] > 0.5)), float(np.nanmean(off[:, 2] > 0.5))], tempo=[float(np.nanmean(sm(on[:, 3])[~np.isnan(on[:, 3])])), float(np.nanmean(sm(off[:, 3])[~np.isnan(off[:, 3])]))],
                              harmed=harmed, helped=helped, verdict=v)
        x = verdicts[name]
        print(f"{name:44s} {x['changes']:7d} {x['a'][0]:6.1%} -> {x['a'][1]:6.1%} {x['b'][0]:6.1%} -> {x['b'][1]:6.1%} {x['bars'][0]:5.1%} -> {x['bars'][1]:5.1%} {x['tempo'][0]:5.1%} -> {x['tempo'][1]:5.1%} {harmed:6d} {helped:6d} {v}")
    return verdicts


if __name__ == "__main__":
    mode = sys.argv[1]
    with ProcessPoolExecutor(4) as ex:
        R = dict(ex.map(functools.partial(one, mode=mode), SONGS, chunksize=4))
    if mode == "check":
        bad = [k for k, v in R.items() if not v]
        print(len(R), "songs; tm() with nothing off differs from chart.tempo_map on", len(bad), bad[:10]); sys.exit(1 if bad else 0)
    ids = list(R); lag0 = [s["id"] for s in SONGS if s["lag"] == 0]
    print("grids today:", sum(R[i]["steady"] for i in ids), "steady,", sum(R[i]["audio"] for i in ids), "made steady by the second opinion,",
          sum(R[i]["jump"] for i in ids), "with a beat-jump,", sum(R[i]["doubled"] for i in ids), "doubled")
    out = {"all": table(R, ids, "All 542 confident-sync validation songs"), "lag0": table(R, lag0, "Only songs whose human chart needed no sync correction")}
    json.dump(dict(out, songs=R), open("runs/grid_rules.json", "w"), default=lambda x: x if not isinstance(x, np.generic) else x.item())
