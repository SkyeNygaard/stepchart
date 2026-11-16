"""Prototype: decide steady vs wandering by which grid the song's own sounds sit on better. CPU, tracked beats from cache."""
import sys, json, glob, numpy as np
sys.path.insert(0, "src")
from prep import decode, logmel
from chart import tempo_map, comb_fit, comb_score, onset_strength, GRID_SHIFT, Grid
cache = json.load(open("/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad/beats_cache.json"))

def grid_score(o, grid, last):
    """Mean onset strength on a grid's quarter- and 8th-note lines (8ths count 0.6), and the share of clear sound starts within 15 ms of a 16th line."""
    x = grid.time_at(np.arange(0, last, 0.5)) * 100; x = x[(x >= 1) & (x < len(o) - 2)]; i = np.floor(x).astype(int); a = x - i
    v = o[i] * (1 - a) + o[i + 1] * a; s = float((v * np.where(np.arange(len(v)) % 2 == 0, 1.0, 0.6)).mean())
    pk = np.flatnonzero((o[1:-1] > 1.0) & (o[1:-1] >= o[:-2]) & (o[1:-1] > o[2:])) / 100; b = grid.beat_at(pk) * 4
    near = np.abs(grid.time_at(np.round(b) / 4) - pk) < 0.015
    return s, float(near.mean())

def steady_candidate(o, beats):
    d = np.diff(beats); med = float(np.median(d)); per = []
    for a in np.arange(beats[0], beats[-1] - 12, 12.0):
        b = beats[(beats >= a) & (beats < a + 24)]
        if len(b) >= 12:
            c = med * np.linspace(0.94, 1.06, 1201); per.append(c[int(np.argmax([comb_fit(b, p)[0] for p in c]))])
    P0 = float(np.median(per)); mid = len(o) / 200
    best = (-1, 0, P0)
    for pp in P0 * (1 + np.linspace(-0.004, 0.004, 321)):          # tempo to 1 part in 40,000; the phase anywhere in the beat
        ph = np.arange(0, pp, 0.004); sc = [comb_score(o, t, pp) for t in ph]; k = int(np.argmax(sc))
        if sc[k] > best[0]: best = (sc[k], ph[k], pp)
    return best, P0, per

for path, c in cache.items():
    beats = np.array(c["beats"]); downs = np.array(c["downs"]); mel = logmel(decode(path)); on = onset_strength(mel); o = (on / (on.std() + 1e-6)).astype(np.float32); z = ((on - on.mean()) / (on.std() + 1e-6)).astype(np.float32)
    pinned, info = tempo_map(beats - GRID_SHIFT, downs, onset=on); last = float(pinned.beat_at(len(o) / 100))
    (s, t0, pp), P0, per = steady_candidate(z, beats)
    steady = Grid([0.0, 4.0], [t0, t0 + 4 * pp])
    sp, np_ = grid_score(z, pinned, last); ss, ns = grid_score(z, steady, (len(o) / 100 - t0) / pp)
    print(f"{path.split('/')[-1][:34]:34s} now: {'steady' if info['steady'] else 'wanders'} {info['bpm']:.3f} | section tempos: median {60 / P0:.2f}, spread {np.percentile(60 / np.array(per), 25):.1f}-{np.percentile(60 / np.array(per), 75):.1f} | best steady grid {60 / pp:.3f} BPM"
          f" | sound on grid lines: current {sp:.3f}, steady {ss:.3f} | clear sounds within 15 ms of a 16th: current {np_:.0%}, steady {ns:.0%}")
