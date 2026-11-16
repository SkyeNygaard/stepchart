import sys, time, numpy as np, torch
sys.path.insert(0, "src"); sys.path.insert(0, sys.argv[0].rsplit("/", 1)[0])
import bars, fastbars
from bars import BARS_IN
th = int(sys.argv[1]); B = int(sys.argv[2])
if th: torch.set_num_threads(th)
model, ck = bars.load_model("b5", torch.device("cpu")); V = len(ck["vocab"]); F_ = model.feat.in_features; rng = np.random.default_rng(0); N, W = 400, 128
full = {"feat": rng.normal(size=(B, N, F_)).astype(np.float32), "prev": rng.integers(0, V, (B, N)), "ref": rng.integers(0, V + 2, (B, N)), "refsim": rng.random((B, N, 2)).astype(np.float32),
        "pos": np.tile(np.minimum(np.arange(N), 255), (B, 1)), "phase": np.tile(np.arange(N) % 8, (B, 1)),
        "slot": rng.integers(0, 5, B), "meter": rng.integers(1, 20, B), "pack": rng.integers(0, ck["n_packs"], B), "fam": rng.integers(0, 4, B), "code": rng.integers(0, 9, B)}
fast = fastbars.cached(model); ts = []
for i in range(N):
    x = {k: (v if k in BARS_IN[6:] else v[:, max(0, i + 1 - W):i + 1]) for k, v in full.items()}
    t = time.perf_counter(); fast(x); ts.append(time.perf_counter() - t)
ts = np.array(ts) * 1000
print(f"threads {th or 'default (' + str(torch.get_num_threads()) + ')'}, {B} rows: mean {ts.mean():.2f} ms, typical step {np.median(ts):.2f} ms, slowest (a rebuild) {ts.max():.1f} ms, total for {N} calls {ts.sum():.0f} ms")
