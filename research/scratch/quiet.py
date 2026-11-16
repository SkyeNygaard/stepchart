"""Library songs: stretches of 8 s or more without a step at the song's top level, and what the music is doing there:
loudness against the song's typical (dB), clear sound starts per second against the song's typical."""
import sys, re, glob, json, os, numpy as np
sys.path.insert(0, "src")
from prep import decode, logmel
from chart import onset_strength
rows = []
for f in sorted(glob.glob("songs/*/info.json")):
    d = os.path.dirname(f); sm = glob.glob(d + "/*.sm"); og = glob.glob(d + "/*.ogg")
    if not sm or not og or "Blind" in d: continue
    s = open(sm[0], errors="ignore").read(); off = -float(re.search(r"#OFFSET:([-\d.]+)", s).group(1)); bp = [tuple(map(float, x.split("="))) for x in re.search(r"#BPMS:([^;]*)", s).group(1).split(",")]
    def t_of(beat):
        t, pb, pbpm = off, 0.0, bp[0][1]
        for b, bpm in bp[1:]:
            if beat <= b: break
            t += (b - pb) * 60 / pbpm; pb, pbpm = b, bpm
        return t + (beat - pb) * 60 / pbpm
    charts = []
    for m in re.finditer(r"#NOTES:(.*?);", s, re.S):
        p = m.group(1).split(":"); meas = p[-1].strip().split(","); ts = []
        for i, me in enumerate(meas):
            r = [x.strip() for x in me.strip().splitlines() if x.strip() and not x.strip().startswith("//")]
            ts += [t_of(4 * (i + j / len(r))) for j, row in enumerate(r) if any(c in "124" for c in row)]
        charts.append((int(p[3].strip()), np.array(ts)))
    lv, t = max(charts, key=lambda c: c[0]); mel = np.asarray(logmel(decode(og[0])), np.float32); on = onset_strength(mel); z = (on - on.mean()) / (on.std() + 1e-6)
    loud = mel.max(1) if mel.ndim == 2 else mel; loud = 10 * np.log10(np.exp(mel).sum(1) + 1e-9) if mel.min() < 0 else 10 * np.log10(mel.sum(1) + 1e-9)
    pk = np.flatnonzero((z[1:-1] > 1.0) & (z[1:-1] >= z[:-2]) & (z[1:-1] > z[2:])) / 100
    a0, a1 = t.min(), t.max(); body = (np.arange(len(loud)) / 100 >= a0) & (np.arange(len(loud)) / 100 <= a1); typ_l = np.median(loud[body]); typ_r = ((pk >= a0) & (pk <= a1)).sum() / max(a1 - a0, 1)
    gaps = [(x, y) for x, y in zip(t[:-1], t[1:]) if y - x >= 8]; tot = sum(y - x for x, y in gaps)
    for x, y in gaps:
        m = slice(int(x * 100) + 50, int(y * 100) - 50); rows.append((os.path.basename(d)[:34], lv, round(x), round(y - x), round(float(np.median(loud[m]) - typ_l), 1), round(((pk >= x + 0.5) & (pk <= y - 0.5)).sum() / max(y - x - 1, 1) / max(typ_r, 1e-6), 2), round(tot / (a1 - a0), 2)))
print(f"{len(rows)} stretches of 8 s or more without a step at the top level, in {len({r[0] for r in rows})} songs")
print("song | top level | starts at (s) | lasts (s) | loudness against the song's typical (dB) | sound starts per second against typical | share of song in such stretches")
for r in sorted(rows, key=lambda r: -r[5]): print("  ", r)
alive = [r for r in rows if r[4] > -6 and r[5] > 0.6]; print(f"as loud as the rest (within 6 dB) and at least 0.6 of the usual sound starts: {len(alive)} stretches, {sum(r[3] for r in alive)} s, in {len({r[0] for r in alive})} songs")
