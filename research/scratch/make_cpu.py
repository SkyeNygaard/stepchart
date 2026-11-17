"""One song through the local generator on the processor (the GPU is busy): python make_cpu.py <audio> <title> [artist]"""
import sys, json, time, pathlib
sys.path.insert(0, "src")
import torch, generate, library
t = time.time(); meta = json.load(open("runs/meta.json"))
info = generate.make(sys.argv[1], title=sys.argv[2], artist=sys.argv[3] if len(sys.argv) > 3 else None, meta=meta, dev=torch.device("cpu"))
library.write_index()
print(json.dumps({k: info.get(k) for k in ("title", "bpm", "steady", "jump", "folder")}), "| levels", [c["level"] for c in info["charts"]], "|", round(time.time() - t), "s")
