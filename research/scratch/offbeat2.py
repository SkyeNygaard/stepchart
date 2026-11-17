"""The same song, finer: every 4 bars, how many milliseconds the song's sound starts sit after the grid's 8th-note lines
(circular average of clear onsets), and how sharply they agree (0..1)."""
import sys, numpy as np, pickle, pathlib
sys.path.insert(0, "src")
from prep import decode, logmel
import beats as B
from chart import tempo_map, onset_strength
path = sys.argv[1]; cache = pathlib.Path(sys.argv[0]).with_suffix(".pkl")
if cache.exists(): mel, bt, dn = pickle.load(open(cache, "rb"))
else:
    mel = np.asarray(logmel(decode(path)), np.float32); r = B.track(decode(path, 22050), "cpu"); bt, dn = r[-2], r[-1]; pickle.dump((mel, bt, dn), open(cache, "wb"))
on = onset_strength(mel); grid, info = tempo_map(bt, dn, onset=on); z = (on - on.mean()) / (on.std() + 1e-6); period = 60 / info["bpm"]
pk = np.flatnonzero((z[1:-1] > 1.0) & (z[1:-1] >= z[:-2]) & (z[1:-1] > z[2:])) + 1; w = z[pk]; t = pk / 100.0 + 0.005      # clear sound starts (10 ms frames, centre)
half = period / 2; ph = np.exp(2j * np.pi * (t - grid.time_at(0)) / half)
print(info["bpm"], "BPM; a beat is", round(1000 * period), "ms. Every 16 beats: ms after the nearest 8th-note line | agreement | onsets")
nb = int(grid.beat_at(len(mel) / 100)); out = []
for b in range(0, nb, 16):
    a, e = grid.time_at(b), grid.time_at(b + 16); m = (t >= a) & (t < e)
    if m.sum() < 6: out.append((b, a, np.nan, 0, int(m.sum()))); continue
    c = (ph[m] * w[m]).sum() / w[m].sum(); out.append((b, a, np.angle(c) / (2 * np.pi) * half * 1000, abs(c), int(m.sum())))
for b, a, ms, r, n in out: print(f"  beat {b:4d}  {int(a // 60)}:{a % 60:04.1f}  {ms:+6.1f} ms  {r:.2f}  ({n})")
