"""Identity check for fast_write.py (NOTEBOOK 11-17, "Plan: where a song's time goes with f6"), on validation charts
spread over all lengths: (1) with the human chart given, the fast writer's log-chances against fill2.scores' at every
half bar (largest difference); (2) charts written from nothing by fill2.decode "write" and by fast_write.decode with
exact=True, same seed: half bars that differ, and the seconds each took (rough unless the machine is idle).
  env DEV=cpu python research/scratch/fast_check.py f6 [charts]"""
import sys, os, time, pickle
sys.path[:0] = ["src", "research/scratch"]
os.environ["GUIDE"] = "1"
NAME = sys.argv[1]; NUM = int(sys.argv[2]) if len(sys.argv) > 2 else 8; sys.argv = ["fill2.py", NAME]
import numpy as np
import fill2, fill, fine_lib, fast_write
from fill import CTX

fine_lib.use(("val",)); rows = pickle.load(open(f"{fill.DATA}/val.pkl", "rb")); fill.prepare(rows)
m = fill.load(NAME); m.feat.tabulate(fill.dev)
rows = sorted(rows, key=lambda r: len(r["tok"])); pick = [rows[i] for i in np.linspace(0, len(rows) - 1, NUM).astype(int)]
print(f"{NAME} on {fill.dev}: {NUM} validation charts of {[len(r['tok']) for r in pick]} half bars (longest stored {len(rows[-1]['tok'])})", flush=True)
worst = 0.0
for r in pick:
    toks = np.asarray(r["tok"]).copy()
    for a in range(0, len(toks), CTX):
        slow = fill2.scores(m, [r], [toks], [a])[0]
        for k, lp in fast_write.scores_at(m, r, toks, a):
            f = np.isfinite(lp) & (lp > -1e8); worst = max(worst, float(np.abs(lp[f] - slow[k][f]).max()))
print(f"(1) human chart given: largest difference in log-chance {worst:.2e}", flush=True)
diff = total = 0; ts = tf = 0.0
for i, r in enumerate(pick):
    t0 = time.time(); a = np.asarray(fill2.decode(m, [r], "write", [7, i])[0]); t1 = time.time(); b = np.asarray(fast_write.decode(m, r, [7, i], exact=True)); t2 = time.time()
    diff += int((a != b).sum()); total += len(a); ts += t1 - t0; tf += t2 - t1
    print(f"  chart {i}: {len(a)} half bars, {int((a != b).sum())} differ; {t1 - t0:.2f} s against {t2 - t1:.2f} s", flush=True)
print(f"(2) written from nothing, same random numbers: {diff} of {total} half bars differ; {ts:.1f} s against {tf:.1f} s", flush=True)
