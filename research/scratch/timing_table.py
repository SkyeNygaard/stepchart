"""What the beat tracker and the timing network make of a song, 5 s at a time, with the site's own network files (web/models,
ONNX Runtime on the CPU): for play reports like "no notes while he raps" - is it the timing network that hears nothing?
  python research/scratch/timing_table.py <audio> [levels, default 9,16]
beats: beats the tracker found; expect L: the timing network's expected steps (sum of its step chances) at that level;
sure L: moments it gives a chance of 0.5 or more (what generate.timing_steps counts as "music to step on")."""
import sys, json, numpy as np
sys.path.insert(0, "src")
from prep import decode, logmel
from nets import drive, ort_runner
from beats import track_steps
from place import beat_features, NBEAT, STYLES
from place3 import predict_steps, PACK_INDEX

levels = [int(x) for x in (sys.argv[2] if len(sys.argv) > 2 else "9,16").split(",")]
meta = json.load(open("web/models/meta.json")); slots = meta["level_slots"]
mel, wav22 = logmel(decode(sys.argv[1])), decode(sys.argv[1], 22050); T = len(mel); W = 500
run = ort_runner("web/models")

def gen():
    logits, beats, downs = yield from track_steps(wav22)
    bf = beat_features(logits, beats, T); bf[:, NBEAT:] = 1.0
    probs = {}
    for lv in levels:
        probs[lv] = yield from predict_steps(mel, bf, int(slots[str(lv)]), STYLES["ddr_ac"], pack=PACK_INDEX.get(meta.get("pack"), 0), meter=lv)
    return beats, probs
beats, probs = drive(gen(), run)
beats = np.asarray(beats)
print("time      beats" + "".join(f"  expect L{lv}  sure L{lv}" for lv in levels))
for a in range(0, T, W):
    row = f"{a // 100:4d}-{(a + W) // 100:<4d} {((beats >= a / 100) & (beats < (a + W) / 100)).sum():4d}"
    for lv in levels:
        p = probs[lv][a:a + W]; row += f"  {p.sum() / 1.5:8.1f}  {int((p >= 0.5).sum()):7d}"
    print(row)

# the "dynamics" nudge (generate.timing_steps: logit + DYNAMICS x intensity, intensity floored at QUIET) and what the
# rhythm network sees of the sound (bars.onset_z: loudness-rise in the song's own standard deviations)
from generate import intensity, DYNAMICS
import bars
arc = DYNAMICS * intensity(mel); z = bars.onset_z(mel, T); lv = levels[0]
q = np.clip(probs[lv].astype(np.float64), 1e-6, 1 - 1e-6); pushed = 1 / (1 + np.exp(-(np.log(q / (1 - q)) + arc)))
print(f"\nlevel {lv}: time, nudge (log-odds), expect before, expect after, sound starts z>0.5 %, z>2 %")
for a in range(0, T, W):
    print(f"{a // 100:4d}-{(a + W) // 100:<4d} {arc[a:a + W].mean():6.2f} {probs[lv][a:a + W].sum() / 1.5:7.1f} {pushed[a:a + W].sum() / 1.5:7.1f} {100 * (z[a:a + W] > 0.5).mean():6.0f} {100 * (z[a:a + W] > 2).mean():6.1f}")
