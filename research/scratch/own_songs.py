"""11-20: Skye's three complaints, counted on the stored charts of Skye's own songs (songs/<title> and its versions),
one level per song, every version on disk. No new chart is written.
  quiet pace   steps a second in the quietest fifth of the song (5 s windows by generate.intensity), as % of the chart's own pace
  peak         most steps in any 2 s, as steps a second; and steps closer than 0.1 s to the one before (over 10 a second)
  follows      flow.music_fit: how closely steps per 10 s follow the song's intensity; and its spread
  python research/scratch/own_songs.py 13 "King Kunta" "No Role Modelz" "HUMBLE." """
import sys, json, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
from preview import chart_json
from prep import decode, logmel
from generate import intensity, audible
from flow import music_fit
LEVEL = int(sys.argv[1])
for base in sys.argv[2:]:
    folders = sorted([d for d in pathlib.Path("songs").iterdir() if d.is_dir() and (d.name == base or d.name.startswith(base + " ("))], key=lambda d: d.stat().st_mtime)
    audio = next((f for d in folders for f in d.iterdir() if f.suffix in (".ogg", ".mp3", ".wav", ".m4a", ".flac")), None)
    if audio is None: print(base, ": no audio"); continue
    mel = np.asarray(logmel(decode(audio)), np.float32); arc, ev = intensity(mel), audible(mel); T = len(arc) / 100.0
    w = np.arange(0, int(T // 5)); loud = np.array([arc[k * 500:(k + 1) * 500].mean() for k in w]); quiet = w[np.argsort(loud)[:max(len(w) // 5, 1)]]
    print(f"== {base}  ({T:.0f} s; quietest fifth = {len(quiet)} five-second windows)")
    for d in folders:
        sm = next(d.glob("*.sm"), None)
        if sm is None or any(x in d.name for x in ("(drums)", "(vocals)")): continue
        info = json.load(open(d / "info.json")) if (d / "info.json").exists() else {}
        ch = chart_json(sm)["charts"]; c = min(ch, key=lambda c: abs(c["meter"] - LEVEL)); t = np.unique(np.array([n[0] for n in c["notes"]], float))
        pace = len(t) / max(t[-1] - t[0], 1.0); inq = sum(((t >= k * 5) & (t < (k + 1) * 5)).sum() for k in quiet) / (5.0 * len(quiet))
        peak = int((np.searchsorted(t, t + 2.0, "left") - np.arange(len(t))).max()) / 2.0; fast = int((np.diff(t) < 0.1).sum()); m = music_fit(t, ev, arc)
        models = ", ".join(str(x) for x in info.get("models", []))[:44] or str(info.get("made", ""))[:44]
        print(f"   {d.name[len(base):].strip() or '(library)':16s} level {c['meter']:2d} | {len(t):4d} steps, {pace:.2f} a second, first at {t[0]:5.1f} s, last {T - t[-1]:5.1f} s before the end | quiet fifth at {100 * inq / pace:3.0f}% of its pace"
              f" | peak {peak:.1f} a second, {fast:3d} steps under 0.1 s apart, longest fast run {m['longest run of steps under 0.17 s apart, steps']:3d} | follows loudness {m[next(k for k in m if 'follow' in k)]:.2f}, spread {m[next(k for k in m if 'spread' in k)]:.2f} | {models}")
