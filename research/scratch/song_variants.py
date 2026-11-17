"""One song through the site's own analysis (web/models, ONNX Runtime on the CPU), as is and with one change at a time, steps
per 5 s side by side: for finding which part of the generator causes a play report.
  python research/scratch/song_variants.py <audio> <title> <artist> [levels to show, default 9,16]
Variants: as is | dynamics off (meta dynamics=0) | sound starts ignored where the mix is more than GATE dB below the
song's typical level (bars.onset_z patched; the typical level is the median of the 0.5 s-smoothed mix level)."""
import sys, json, numpy as np
sys.path.insert(0, "src")
from prep import decode, logmel
from nets import drive, ort_runner
import generate, bars

GATE = 15.0
audio, title, artist = sys.argv[1:4]; show = [int(x) for x in (sys.argv[4] if len(sys.argv) > 4 else "9,16").split(",")]
meta = json.load(open("runs/meta.json")); mel, wav22 = logmel(decode(audio)), decode(audio, 22050); T = len(mel)
lvl = np.convolve(np.asarray(mel, np.float32).mean(1), np.ones(50) / 50, "same") * 10 / np.log(10)   # dB-like, 0.5 s smoothed
quiet = lvl < np.median(lvl) - GATE
print(f"frames more than {GATE:.0f} dB below the song's typical level: {quiet.mean():.1%}; first 20 s: {quiet[:2000].mean():.0%}")
z0 = bars.onset_z

def gated(m, n):
    z = z0(m, n); return np.where(np.r_[quiet, np.zeros(max(n - T, 0), bool)][:n], np.minimum(z, -1.0), z).astype(np.float32)

def steps(m, patch=False):
    bars.onset_z = gated if patch else z0
    song = drive(generate.timing_steps(mel, wav22, title, artist, "x.ogg", m), ort_runner("web/models"))
    return {c["level"]: np.asarray(c["t"]) for c in song["todo"]}

V = {"as is": steps(meta), "dynamics off": steps(dict(meta, dynamics=0.0)), f"gate {GATE:.0f} dB": steps(meta, True)}
for lv in show:
    print(f"\nlevel {lv} (or the nearest kept), steps per 5 s:", " | ".join(V))
    pick = {k: min(v, key=lambda l: abs(l - lv)) for k, v in V.items()}
    print("  kept levels:", " | ".join(f"{k}: {pick[k]}" for k in V))
    for a in range(0, T // 100, 5):
        print(f"  {a:4d}-{a + 5:<4d}" + "".join(f" {((V[k][pick[k]] >= a) & (V[k][pick[k]] < a + 5)).sum():6d}" for k in V))
