"""Full songs through the analysis as the site runs it (no separated parts), with a chosen rhythm network, on the GPU: per level
the average steps a second, the busiest 8 s, the longest run of steps under 0.17 s apart, rests over 10 s, steps where the
mix is 15 dB below the song's typical level, stray steps (nothing else within 2 s) - and steps in named stretches.
For Skye's play reports (Wesley's Theory: arrows over a quiet intro, nothing at 3:00-3:30, lumpy levels).
  python research/scratch/full_song_check.py <rhythm model> <audio> <title> [<audio> <title> ...]"""
import sys, json, numpy as np, torch
sys.path.insert(0, "src")
from prep import decode, logmel
from nets import drive
import generate, bars

meta = dict(json.load(open("runs/meta.json")), bars=sys.argv[1], vocal_led=False); dev = torch.device("mps")
placer = generate.load_placer(meta["placer"], dev)[0]; arrow = generate.load_arrows(meta["arrows"], dev)
run = generate.fast_runner(meta, dev, placer, arrow)
SPANS = {"intro 0-15 s": (0, 15), "3:00-3:30": (180, 210)}
for audio, title in zip(sys.argv[2::2], sys.argv[3::2]):
    mel, wav22 = logmel(decode(audio)), decode(audio, 22050); T = len(mel)
    quiet = bars.level_below(mel, T) > 15
    song = drive(generate.timing_steps(mel, wav22, title, "", "x.ogg", meta), run)
    print(f"{title} ({T / 6000:.1f} min), rhythm {sys.argv[1]}: level, steps/s, most in 8 s, longest fast run, rests over 10 s (longest), "
          f"near-silence steps, stray per 100" + ("".join(f", {k}" for k in SPANS) if T > 21000 else ""))
    for c in sorted(song["todo"], key=lambda c: c["level"]):
        t = np.unique(np.round(c["t"], 3)); g = np.diff(t); per8 = (np.searchsorted(t, t + 8.0) - np.arange(len(t))).max()
        run_, best = 0, 0
        for f in g < 0.17: run_ = run_ + 1 if f else 0; best = max(best, run_)
        lone = (np.r_[np.inf, g] > 2) & (np.r_[g, np.inf] > 2); fr = np.clip(np.round(t * 100).astype(int), 0, T - 1)
        print(f"  {c['level']:2d}: {len(t) / (t[-1] - t[0]):4.1f} {per8:4d} {best + 1:4d}  {int((g > 10).sum())} ({g.max():4.1f} s)  {int(quiet[fr].sum()):3d}  {100 * lone.mean():4.1f}"
              + ("".join(f"  {int(((t >= a) & (t < b)).sum()):4d}" for a, b in SPANS.values()) if T > 21000 else ""))
