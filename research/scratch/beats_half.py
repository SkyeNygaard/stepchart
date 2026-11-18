"""Can the beat tracker's file go out with 16-bit weights too? (NOTEBOOK 11-18, queue98 plan 2b.) The exported beat tracker
(small0) and the same file through export_onnx.half(), each run with ONNX Runtime on the CPU over the same songs; per song:
are the beat and bar-start times identical, and is the chart's tempo grid (chart.tempo_map, as the generator calls it)
the same - tempo within 0.01 BPM, beat 0 within 1 ms?
  python research/scratch/beats_half.py <model folder> [songs]"""
import sys, json, pickle, shutil, pathlib, tempfile
sys.path[:0] = ["src"]
import numpy as np
from place import usable
from prep import decode
from nets import drive, ort_runner
from beats import track_steps
from chart import tempo_map, onset_strength
from export_onnx import half

src = pathlib.Path(sys.argv[1]); n = int(sys.argv[2]) if len(sys.argv) > 2 else 100
tmp = pathlib.Path(tempfile.mkdtemp()); shutil.copytree(src, tmp / "half", dirs_exist_ok=True)
meta = json.load(open(tmp / "half/meta.json")); f = tmp / "half" / meta["files"]["beats"]["parts"][0]
assert len(meta["files"]["beats"]["parts"]) == 1
half(f); print(f"beat tracker file: {(src / f.name).stat().st_size / 1e6:.2f} MB -> {f.stat().st_size / 1e6:.2f} MB")
full, halved = ort_runner(str(src)), ort_runner(str(tmp / "half"))
S = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == "val" and usable(s)]
S = S[:: max(len(S) // n, 1)][:n]
same_beats = same_grid = 0
for s in S:
    wav = decode(s["audio"], 22050); mel = np.load(f"data/feat/{s['id']}.npy")
    (la, ba, da), (lb, bb, db) = drive(track_steps(wav), full), drive(track_steps(wav), halved)
    sb = len(ba) == len(bb) and len(da) == len(db) and np.allclose(ba, bb) and np.allclose(da, db); same_beats += sb
    ga, _ = tempo_map(ba, da, onset=onset_strength(mel)); gb, _ = tempo_map(bb, db, onset=onset_strength(mel))
    sg = len(ga.bpms) == len(gb.bpms) and all(abs(x[1] - y[1]) < 0.01 for x, y in zip(ga.bpms, gb.bpms)) and abs(ga.offset - gb.offset) < 0.001; same_grid += sg
    if not (sb and sg):
        print(f"  {s['id']}: beats {'same' if sb else 'differ'} ({len(ba)} / {len(bb)}), grid {'same' if sg else f'differs: {ga.bpms[:2]} {ga.offset:.4f} / {gb.bpms[:2]} {gb.offset:.4f}'}", flush=True)
print(f"{len(S)} songs: beat times identical on {same_beats}, tempo grid identical on {same_grid}")
shutil.rmtree(tmp)
