"""Shared by the grid experiments (CPU only; data kept by slip_cache.py): a song's kept data, and its 5 s windows sorted by
how the moments the timing network is half sure of (0.25+, level 12) sit on a grid's eighth-note lines:
  0 on the grid   median within 15% of an 8th note of the nearest line, spread (quartiles) 60 ms or less
  1 shifted       median further off, spread 60 ms or less        (a clock that moved: a grid can follow it)
  2 loose         spread over 60 ms                                (no steady clock, or a tempo of its own)
Only windows with 5+ such moments, between the first and last moment it is sure of (0.5+)."""
import sys, pathlib, numpy as np
sys.path.insert(0, "src")
from chart import tempo_map, onset_strength

def load(path):
    d = np.load(path); return dict(name=pathlib.Path(path).stem, mel=d["mel"].astype(np.float32), raw=d["raw"].astype(np.float32), beats=d["beats"], downs=d["downs"])

def peaks(raw, th=0.25):
    return (np.flatnonzero((raw[1:-1] >= th) & (raw[1:-1] >= raw[:-2]) & (raw[1:-1] > raw[2:])) + 1) / 100.0

def windows(g, raw):
    """-> [(start second, kind 0/1/2, median offset in seconds, spread in seconds, moments)]"""
    pk = peaks(raw); sure = np.flatnonzero(raw >= 0.5) / 100.0; out = []
    if len(sure) < 8: return out
    bt = np.asarray(g.beat_at(pk), float); near = np.round(bt * 2) / 2; d = pk - np.asarray(g.time_at(near), float); sp = np.asarray(g.time_at(near + 0.5), float) - np.asarray(g.time_at(near), float)
    for s in range(int(sure[0] // 5) * 5 + 5, int(sure[-1] // 5) * 5, 5):
        w = (pk >= s) & (pk < s + 5)
        if w.sum() < 5: continue
        spread = float(np.percentile(d[w], 75) - np.percentile(d[w], 25)); med = float(np.median(d[w])); rel = abs(float(np.median(d[w] / sp[w])))
        out.append((s, 2 if spread > 0.06 else 1 if rel > 0.15 else 0, med, spread, int(w.sum())))
    return out

def grid_of(song, **kw):
    return tempo_map(song["beats"], song["downs"], onset=onset_strength(song["mel"]), **kw)

if __name__ == "__main__":
    tot = np.zeros(3, int)
    for f in sorted(pathlib.Path("runs/slip_cache").glob("*.npz")):
        s = load(f); g, info = grid_of(s); W = windows(g, s["raw"]); c = np.bincount([w[1] for w in W], minlength=3); tot += c
        print(f"{s['name'][:26]:26s} {info['bpm']:7.2f} BPM {'steady' if info['steady'] else 'UNSTEADY':8s}{' jump at ' + str(info['jump']['seconds']) + ' s, ' + str(info['jump']['ms']) + ' ms' if 'jump' in info else '':28s} | on {c[0]:3d}  shifted {c[1]:2d}  loose {c[2]:2d} | shifted: "
              + " ".join(f"{w[0]}({1000 * w[2]:+.0f})" for w in W if w[1] == 1)[:80] + " | loose: " + " ".join(str(w[0]) for w in W if w[1] == 2)[:60])
    print(f"ALL: {tot.sum()} windows | on the grid {tot[0]} | shifted {tot[1]} | loose {tot[2]}")


def pulse(beats, beat_s):
    """The finer yardstick (11-17): moments given as beat positions on some grid. Do they bunch around that grid's 16th
    lines or its triplet (24th) lines?  -> (0 pulse on the lines | 1 pulse, shifted | 2 no pulse, offset in seconds, bunching)
    Bunching is 0 for moments spread evenly between lines and 1 for all at one offset; evenly spread moments reach
    1.73 / sqrt(count) only once in 20 tries, so that (and never under 0.5) is the bar. On the lines = within 20 ms,
    the width bars.near reads the timing network with. beat_s: seconds per beat there."""
    b = np.asarray(beats, float); z = {n: np.exp(2j * np.pi * n * b).mean() for n in (4, 6)}; n = max(z, key=lambda k: abs(z[k]))
    r, off = abs(z[n]), float(np.angle(z[n]) / (2 * np.pi * n) * beat_s)
    return (2 if r < max(0.5, 1.73 / np.sqrt(len(b))) else 0 if abs(off) <= 0.02 else 1), off, float(r)

def windows2(g, raw, least=5):
    """as windows(), sorted by pulse(): -> [(start second, kind, offset s, bunching, moments)]"""
    pk = peaks(raw); sure = np.flatnonzero(raw >= 0.5) / 100.0; out = []
    if len(sure) < 8: return out
    bt = np.asarray(g.beat_at(pk), float)
    for s in range(int(sure[0] // 5) * 5 + 5, int(sure[-1] // 5) * 5, 5):
        w = (pk >= s) & (pk < s + 5)
        if w.sum() < least: continue
        m = bt[w].mean(); k, off, r = pulse(bt[w], float(np.diff(np.asarray(g.time_at([m, m + 1]), float))[0])); out.append((s, k, off, r, int(w.sum())))
    return out
