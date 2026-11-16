"""Why does the whole analysis differ between PyTorch (bars.cached) and ONNX Runtime (the exported step network)?
Run both on the export's check song, find the first "bars" request where they part, and look at the draw before it."""
import sys, json, numpy as np, torch
sys.path.insert(0, "src")
import generate, prep, nets, bars, place3, arrows
site = "/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad/site/models"
meta = json.load(open("runs/meta.json")); cpu = torch.device("cpu"); path = "songs/Dance Music/Dance Music.ogg"
w22 = prep.decode(path, 22050); mel = prep.logmel(prep.decode(path))
placer, arrow = place3.load_model(meta["placer"], cpu)[0], arrows.load_model(meta["arrows"], cpu); bar_net = generate.bars_model(meta, cpu)
base = nets.torch_runner(cpu, placer=placer, arrow=arrow, beats=meta.get("beats", "final0")); kept = bars.cached(bar_net); ort = nets.ort_runner(site)
logs = {"torch": [], "onnx": []}
def spy(run, key):
    def r(name, x):
        out = run(name, x)
        if name == "bars": logs[key].append((x["prev"].copy(), x["meter"].copy(), out[0].copy()))
        return out
    return r
a = nets.drive(generate.timing_steps(mel, w22, "T", "A", "t.ogg", meta), spy(lambda n, x: kept(x) if n == "bars" else base(n, x), "torch"))
# the other networks from PyTorch in both runs, so that only the bar network differs
b = nets.drive(generate.timing_steps(mel, w22, "T", "A", "t.ogg", meta), spy(lambda n, x: ort(n, x) if n == "bars" else base(n, x), "onnx"))
print("PyTorch levels", [c["level"] for c in a["todo"]], [len(c["t"]) for c in a["todo"]]); print("ONNX    levels", [c["level"] for c in b["todo"]], [len(c["t"]) for c in b["todo"]])
T, O = logs["torch"], logs["onnx"]; first = next((i for i, (p, q) in enumerate(zip(T, O)) if p[0].shape != q[0].shape or not np.array_equal(p[0], q[0]) or not np.array_equal(p[1], q[1])), None)
print(f"bars requests: {len(T)} and {len(O)}; first request that differs: {first}")
if first:
    worst = max(float(np.abs(p[2] - q[2]).max()) for p, q in zip(T[:first], O[:first])); print(f"  over the {first} identical requests before it, the two networks' scores differ by at most {worst:.2e}")
    p, q = T[first], O[first]; rows = np.flatnonzero((p[0] != q[0]).any(1)) if p[0].shape == q[0].shape else []
    print(f"  the draw that parted them: request {first - 1}, asked levels {T[first - 1][1][:8].tolist()}, rows that then differ {list(rows)[:6]}")
    if len(rows):
        r = rows[0]; lt, lo = T[first - 1][2], O[first - 1][2]; print(f"    the tokens drawn there: PyTorch {int(p[0][r, -1])}, ONNX {int(q[0][r, -1])}; the scores of those two tokens in that row differ between runtimes by {abs(float(lt[r % len(lt), int(p[0][r, -1])] - lo[r % len(lo), int(p[0][r, -1])])):.2e}")
