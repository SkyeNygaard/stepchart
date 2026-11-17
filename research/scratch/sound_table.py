"""What a song sounds like, 5 s at a time, next to a chart's steps: for diagnosing play reports ("arrows over no music").
  python research/scratch/sound_table.py <audio> [chart.json]
loud: the mix's average level against the song's loudest 5 s, in dB-like units (log-mel, 10 log10 scale; 0 = loudest).
starts: share of 10 ms frames where something audibly starts (generate.audible; human charts put 91-99% of steps there).
chart.json (optional): {"level": [step times in s], ...} -> steps per 5 s per level, and how many sit off an audible start."""
import sys, json, numpy as np
sys.path.insert(0, "src")
from prep import decode, logmel
from generate import audible

mel = logmel(decode(sys.argv[1])); T = len(mel); W = 500
heard = audible(mel); lvl = np.asarray(mel, np.float32).mean(1)
chart = {int(k): np.asarray(v) for k, v in json.load(open(sys.argv[2])).items()} if len(sys.argv) > 2 else {}
loud = np.array([lvl[a:a + W].mean() for a in range(0, T, W)]); loud = 10 / np.log(10) * (loud - loud.max())
print(f"{T / 100:.0f} s; columns: time, loud (0 = loudest 5 s), audible starts %" + "".join(f", L{k} steps (off-sound)" for k in sorted(chart)))
for i, a in enumerate(range(0, T, W)):
    row = f"{a // 100:4d}-{(a + W) // 100:<4d} {loud[i]:6.1f} {100 * heard[a:a + W].mean():5.0f}%"
    for k in sorted(chart):
        t = chart[k]; s = t[(t >= a / 100) & (t < (a + W) / 100)]
        off = sum(not heard[max(0, min(T - 1, int(round(x * 100))))] for x in s)
        row += f" {len(s):4d} ({off:2d})"
    print(row)
