"""Which songs of the library have a beat that jumps mid-song (chart.jump)? Beat tracker on the processor (the GPU is busy).
python lib_jumps.py"""
import sys, pathlib, numpy as np
sys.path.insert(0, "src")
from prep import decode, logmel
import beats as B
from chart import tempo_map, onset_strength
files = [l.split("\t")[0] for l in open("data/my_picks.tsv").read().splitlines() if l.strip() and not l.startswith("#")] + [str(p) for p in sorted(pathlib.Path("data/demo_audio").iterdir()) if p.suffix.lower() in (".mp3", ".ogg", ".wav", ".flac", ".m4a")]
files.append(str(pathlib.Path.home() / "Downloads/Jay-Z-Kanye-SnapYT.App.mp4"))
for f in files:
    if not pathlib.Path(f).exists(): print("missing", f[-60:], flush=True); continue
    try:
        mel = np.asarray(logmel(decode(f)), np.float32); r = B.track(decode(f, 22050), "cpu"); g, info = tempo_map(r[-2], r[-1], onset=onset_strength(mel))
        print(f"{pathlib.Path(f).stem[:44]:44s} {info['bpm']:7.2f} BPM {'steady ' if info['steady'] else 'wanders'} {('JUMP of %+d ms at %d:%02d' % (info['jump']['ms'], info['jump']['seconds'] // 60, info['jump']['seconds'] % 60)) if info.get('jump') else ''}", flush=True)
    except Exception as e: print("failed", f[-50:], repr(e)[:80], flush=True)
