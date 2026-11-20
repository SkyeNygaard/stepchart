"""11-20: the data for the marking page (research/scratch/video_marks.html -> runs/videos/marks.html): one entry per
video already written under runs/videos, with its sound file, length and the automatic candidate stretches
(windows of video_marks.py, read again here so the page can be made before the chart pass has finished)."""
import sys, json, shutil, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
import video_marks as vm
out = []
for name in vm.videos():
    d = vm.OUT / name; ogg = next(d.glob("*.ogg"), None) if d.exists() else None; f = vm.FEAT / (name + ".npz")
    if ogg is None or not f.exists(): continue
    z = np.load(f); R, per = vm.windows(z); st = vm.stretches(vm.kinds(R), R); T = len(z["arc"]) / 100.0
    out.append({"name": name, "audio": f"{d.name}/{ogg.name}", "seconds": round(T, 1), "candidates": [[a, min(b, round(T)), k] for k, a, b in st]})
json.dump(out, open(vm.OUT / "marks_data.json", "w"), ensure_ascii=False, indent=1); shutil.copyfile("research/scratch/video_marks.html", vm.OUT / "marks.html")
print(len(out), "videos on the page;", sum(len(v["candidates"]) for v in out), "candidate stretches")
