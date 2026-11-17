"""How much does a level's step count move from one random draw to the next, with nothing else changed? The same song
analysed in PyTorch (CPU, full-precision weights) under five titles - the title only feeds the random seed. If a level's
count commonly moves by 10% or more, the exporter's "within 10%" wiring check is tighter than the generator's own scatter."""
import sys, json, numpy as np, torch
sys.path.insert(0, "src")
import generate, prep, nets
meta = json.load(open("runs/meta.json")); cpu = torch.device("cpu"); path = "songs/Dance Music/Dance Music.ogg"
w22 = prep.decode(path, 22050); mel = np.asarray(prep.logmel(prep.decode(path)), np.float32)
fast = generate.fast_runner(meta, cpu, generate.load_placer(meta["placer"], cpu)[0], generate.load_arrows(meta["arrows"], cpu))
rows = {}
for title in "TUVWX":
    song = nets.drive(generate.timing_steps(mel, w22, title, "A", "t.ogg", meta), fast)
    for c in song["todo"]:
        rows.setdefault(c["level"], {})[title] = len(c["t"])
    print(title, {c["level"]: len(c["t"]) for c in song["todo"]}, flush=True)
for lv in sorted(rows):
    v = list(rows[lv].values()); print(f"level {lv:2d}: {v}  spread {100 * (max(v) - min(v)) / np.mean(v):.0f}% of the mean" + ("" if len(v) == 5 else f"  (in {len(v)} of 5)"))
