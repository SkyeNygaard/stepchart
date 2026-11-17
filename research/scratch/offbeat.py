"""Where does a song's steady tempo grid leave the beat? Per 10 seconds: where the beat tracker's beats sit against the grid
(in beats; 0 = on it, +-0.5 = on the off-beat) and where the song's own sound starts sit (same units, from the onset curve).
  python offbeat.py <audio file> [cpu|mps]"""
import sys, numpy as np
sys.path.insert(0, "src")
from prep import decode, logmel
import beats as B
from chart import tempo_map, onset_strength
path, dev = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "cpu")
mel = np.asarray(logmel(decode(path)), np.float32); _, bt, dn = B.track(decode(path, 22050), dev) if False else (None, *B.track(decode(path, 22050), dev)[-2:])
on = onset_strength(mel); grid, info = tempo_map(bt, dn, onset=on); print(info, "| tracked beats", len(bt), "| seconds", round(len(mel) / 100, 1))
z = (on - on.mean()) / (on.std() + 1e-6); period = 60 / info["bpm"]; T = len(mel) / 100
wrap = lambda x: (x + 0.5) % 1 - 0.5
print("from s | tracked beats: typical place against the grid (beats), share within 0.1 | the audio's strongest place against the grid (beats) | gap between tracked beats (typical, in grid beats)")
for a in np.arange(0, T, 10.0):
    b = bt[(bt >= a) & (bt < a + 10)]
    ph = wrap(grid.beat_at(b + (-0.0106))) if len(b) else np.array([])
    fr = np.arange(int(a * 100), min(int((a + 10) * 100), len(z))); pos = wrap(grid.beat_at(fr / 100.0)); bins = np.round(pos * 16).astype(int) % 16
    prof = np.array([np.maximum(z[fr][bins == k], 0).mean() if (bins == k).any() else 0 for k in range(16)]); k = int(prof.argmax())
    circ = np.angle(np.exp(2j * np.pi * ph).mean()) / (2 * np.pi) if len(ph) else np.nan
    print(f"{int(a):5d} | {circ:+.2f}  {np.mean(np.abs(wrap(ph - circ)) < 0.1) if len(ph) else 0:.2f}  ({len(b):2d} beats) | {wrap(k / 16):+.3f} (strength {prof[k]:.2f}, on the beat {prof[0]:.2f}, off-beat {prof[8]:.2f}) | {np.median(np.diff(b)) / period if len(b) > 2 else np.nan:.3f}")
