"""generate.bar_rhythms on made-up inputs with a made-up network (scores from a fixed random stream), so a change to it
can be checked for "the whole-bar models still write exactly the same" without a GPU.
  python bars_equal.py save|same [bars model=b3]"""
import sys, json, numpy as np
sys.path.insert(0, "src")
import generate
from nets import drive
class Grid:                                                    # 120 beats a minute, first beat at 0.5 s
    def beat_at(self, t): return (np.asarray(t, float) - 0.5) * 2
    def time_at(self, b): return np.asarray(b, float) / 2 + 0.5
name = sys.argv[2] if len(sys.argv) > 2 else "b3"
meta = dict(json.load(open("runs/meta.json")), bars=name, stamina=json.load(open("runs/stamina.json")))
meta.update(json.loads(sys.argv[3]) if len(sys.argv) > 3 else {})
T = 9000; rng = np.random.default_rng(0); t = np.arange(T) / 100
probs = {lv: np.clip(0.05 + (0.3 + 0.04 * lv) * (np.abs(((t - 0.5) * 2 * 4) % 1 - 0.5) > 0.42) * rng.random(T) * 2, 0, 0.99).astype(np.float32) for lv in range(1, 20)}
mel = rng.normal(size=(T, 80)).astype(np.float32); events = rng.random(T) < 0.2
net = np.random.default_rng(1)
def run(kind, x):
    assert kind == "bars"; V = int(np.load(f"runs/{name}/stock.npz")["vocab"].shape[0]); return [net.normal(size=(len(x["slot"]), V)).astype(np.float32) * 3]
out, code = drive(generate.bar_rhythms(meta, [(0, 2), (1, 5), (2, 8), (3, 11), (4, 14)], probs, Grid(), mel, events, "ddr_ac", True, 3, "check", 0), run)
got = {f"{slot}_{lv}": np.asarray(ticks) for slot, lv, ticks, _ in out}; f = f"{__import__('pathlib').Path(__file__).parent}/bars_equal_{name}{'_' + str(abs(hash(sys.argv[3])) % 9999) if len(sys.argv) > 3 else ''}.npz"
print(name, "style", code, {k: len(v) for k, v in got.items()})
if sys.argv[1] == "save": np.savez(f, **got)
else:
    old = np.load(f); assert set(old.files) == set(got) and all((old[k] == got[k]).all() for k in got), "bar_rhythms writes something different now"; print("same as saved")
