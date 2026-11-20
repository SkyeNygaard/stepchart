"""11-20: can the beat finder we already run tell where a song has no music to step to? For a song folder in songs/:
the audio through the shipped beat finder (small0, on the processor), then per 10 s of audio: how many beats it marks,
how sure it is at its best frames, how loud the mix is against the song (generate.intensity), and how many steps the
stored chart of that folder puts there at one level. Nothing is written.
  python research/scratch/music_here.py "No Role Modelz (even density)" 13"""
import sys, pathlib, numpy as np, torch
sys.path[:0] = ["src", "research/scratch"]
from prep import decode, logmel
from beats import track_steps
from nets import drive, torch_runner
from generate import intensity
from preview import chart_json
folder = pathlib.Path("songs") / sys.argv[1]; LEVEL = int(sys.argv[2]) if len(sys.argv) > 2 else 13
audio = next(f for f in folder.iterdir() if f.suffix in (".ogg", ".mp3", ".wav", ".m4a"))
logits, beats, downs = drive(track_steps(decode(audio, 22050)), torch_runner(torch.device("cpu"), beats="small0"))
p = 1 / (1 + np.exp(-logits[:, 0])); arc = intensity(np.asarray(logmel(decode(audio)), np.float32)); T = len(arc) / 100
ch = chart_json(next(folder.glob("*.sm")))["charts"]; c = min(ch, key=lambda c: abs(c["meter"] - LEVEL)); t = np.unique(np.array([n[0] for n in c["notes"]], float))
bpm = 60 / np.median(np.diff(beats)); print(f"{sys.argv[1]}: {T:.0f} s, about {bpm:.0f} beats a minute, {len(beats)} beats marked; chart level {c['meter']}, {len(t)} steps")
print(" from   beats marked (of about %d expected)   surest beat frames   loudness vs the song   steps in the stored chart" % round(10 * bpm / 60))
for a in range(0, int(T), 10):
    nb = int(((beats >= a) & (beats < a + 10)).sum()); seg = p[a * 50:(a + 10) * 50]; top = float(np.sort(seg)[-max(len(seg) // 25, 1):].mean()) if len(seg) else 0.0
    print(f" {a // 60}:{a % 60:02d}   {nb:3d} {'#' * nb:<22s}  {top:.2f}   {arc[a * 100:(a + 10) * 100].mean():+.2f}   {int(((t >= a) & (t < a + 10)).sum()):3d} {'*' * int(((t >= a) & (t < a + 10)).sum() // 4)}")
