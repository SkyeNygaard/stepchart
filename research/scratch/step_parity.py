"""Is the "one new half bar" network, driven by the kept-work bookkeeping, the same generator as bars.cached with PyTorch?
The same song through generate.timing_steps twice on the CPU: (a) PyTorch with bars.cached, (b) PyTorch for everything
else and ONNX Runtime with the step network for "bars". Levels, step counts and every step time must be identical."""
import sys, json, time, numpy as np, torch, onnxruntime as ort
sys.path.insert(0, "src")
import generate, prep, nets
from bars import BARS_IN
site = "/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad/site"
meta = json.load(open("runs/meta.json")); dev = torch.device("cpu"); path = sys.argv[1] if len(sys.argv) > 1 else "songs/Dance Music/Dance Music.ogg"
w22 = prep.decode(path, 22050); mel = np.asarray(prep.logmel(prep.decode(path)), np.float32)
placer = generate.load_placer(meta["placer"], dev)[0]; arrow = generate.load_arrows(meta["arrows"], dev)
ref_run = generate.fast_runner(meta, dev, placer, arrow)
KEPT = {}
def bars_step(x):                                               # as in the scratch webgen.py
    B, L = x["prev"].shape; n = KEPT.get("n", -1); who = np.stack([x[k] for k in BARS_IN[6:]])
    same = KEPT.get("B") == B and np.array_equal(who, KEPT["who"])
    if same and n < L and np.array_equal(x["prev"][:, L - 1 - n:L - 1], KEPT["prev"]): lo = L - 1
    else: n = 0; lo = L - max(L // 2, 1) if same and L > 1 else 0
    m = L - lo; KEPT.update(B=B, who=who, n=n + m, prev=x["prev"][:, L - (n + m):].copy())
    return {**{k: (x[k] if k in BARS_IN[6:] else x[k][:, lo:]) for k in BARS_IN}, "keep": np.array([n], np.int64)}
so = ort.SessionOptions(); so.intra_op_num_threads = 4; sess = ort.InferenceSession(f"{site}/models/bars_step.onnx", so, providers=["CPUExecutionProvider"]); st = {"kv": None, "calls": 0, "afresh": 0, "worst": 0.0}
base = nets.torch_runner(dev, placer, arrow)
def onnx_run(name, x):
    if name != "bars": return base(name, x)
    want = None
    y = bars_step(x); keep = int(y["keep"][0]); B = y["prev"].shape[0]; st["calls"] += 1; st["afresh"] += keep == 0
    if keep == 0: st["kv"] = np.zeros((6, 2, B, 4, 0, 64), np.float32)
    assert st["kv"].shape[4] == keep and st["kv"].shape[2] == B, (st["kv"].shape, keep, B)
    sc, st["kv"] = sess.run(None, {**{k: np.ascontiguousarray(y[k]) for k in BARS_IN}, "kv": st["kv"]})
    return [sc]
out = {}
for label, run in (("PyTorch, bars.cached", ref_run), ("ONNX step network", onnx_run)):
    t0 = time.time(); song = nets.drive(generate.timing_steps(mel, w22, "Speed test", "", "x.ogg", meta), run); out[label] = song
    print(f"{label:22s} levels {[c['level'] for c in song['todo']]} steps {[len(c['t']) for c in song['todo']]} {time.time() - t0:.1f} s", flush=True)
a, b = out["PyTorch, bars.cached"]["todo"], out["ONNX step network"]["todo"]
same = len(a) == len(b) and all(x["level"] == y["level"] and len(x["t"]) == len(y["t"]) and np.array_equal(x["t"], y["t"]) for x, y in zip(a, b))
print(f"identical levels and step times: {same} | bars calls {st['calls']}, of which started afresh {st['afresh']}")
