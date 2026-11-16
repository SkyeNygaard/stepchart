"""What can our judge see? Human test charts are damaged on purpose, in ways a player would notice, and scored by the judge
(trained to tell human from generated charts on the critic's measures, on songs the scored chart is not from). CPU only."""
import sys, json, pickle, numpy as np
sys.path.insert(0, "src")
from arrows import chart_arrays, step_audio
from flow import critique, music_fit
from generate import audible, intensity
from sklearn.ensemble import HistGradientBoostingClassifier
rows = [r for r in json.load(open("runs/endtoend_test_t2_fin.json"))["charts"] if r.get("critic")]
keys = sorted(k for k in rows[0]["critic"]["human"] if "bars per chart" not in k and "in between" not in k and "sound start" not in k and "intensity" not in k and "per 10 s" not in k) + ["steps on an audible sound start, %", "steps per 10 s follow the song's intensity (-1..1)", "steps per 10 s: spread (std / mean)"]; heard = {}
S = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}; rng = np.random.default_rng(0)
def rebuild(a, bars_order=None, keep=None, state=None, extra=None):
    """A chart from the human's: bars in another order, steps dropped, arrows replaced, steps added. Times follow the human's tempo."""
    beat, st = a["beat"].copy(), (a["state"].copy() if state is None else state)
    if keep is not None: beat, st = beat[keep], st[keep]
    if bars_order is not None:
        b0 = int(np.floor(beat.min() / 4)); bar = np.floor(beat / 4).astype(int) - b0; nb = bar.max() + 1; order = bars_order(nb)
        nb_, ns_ = [], []
        for new, old in enumerate(order):
            m = bar == old; nb_.append(beat[m] - 4 * (old + b0) + 4 * (new + b0)); ns_.append(st[m])
        beat, st = np.concatenate(nb_), np.concatenate(ns_)
    if extra is not None:
        add = np.setdiff1d(np.round(extra * 48), np.round(beat * 48)) / 48; one = np.zeros((len(add), 4), st.dtype); one[np.arange(len(add)), rng.integers(0, 4, len(add))] = 1
        beat, st = np.concatenate([beat, add]), np.concatenate([st, one]); o = np.argsort(beat); beat, st = beat[o], st[o]
    t = np.interp(beat, a["beat"], a["t"]); return t, beat, st
def damages(a):
    beat = a["beat"]; b0 = int(np.floor(beat.min() / 4)); bar = np.floor(beat / 4).astype(int) - b0; nb = bar.max() + 1; n = len(beat)
    per = np.bincount(bar, minlength=nb); busy = np.argsort(-per)[:8]
    rand = np.zeros_like(a["state"]); rand[np.arange(n), rng.integers(0, 4, n)] = 1
    return {"untouched": rebuild(a),
            "bars in random order": rebuild(a, lambda k: rng.permutation(k)),
            "bars sorted sparse to busy": rebuild(a, lambda k: np.argsort(per, kind="stable")),
            "first 4 bars looped": rebuild(a, lambda k: np.arange(k) % 4 + int(np.argmax(per > 0))),
            "30% of steps removed at random": rebuild(a, keep=np.sort(rng.choice(n, int(0.7 * n), replace=False))),
            "every arrow random": rebuild(a, state=rand),
            "all arrows on one panel pair (left, right alternating)": rebuild(a, state=np.eye(4, dtype=a["state"].dtype)[np.where(np.arange(n) % 2, 3, 0)]),
            "8 busiest bars filled with 16ths": rebuild(a, extra=np.concatenate([4 * (b + b0) + np.arange(16) / 4 for b in busy])),
            "every step 30 ms late": (a["t"] + 0.03, beat, a["state"]),
            "steps jittered by 25 ms": (a["t"] + rng.normal(0, 0.025, n), beat, a["state"])}
feats = {}; 
for r in rows:
    s = S[r["id"]]; c = next(c for c in s["charts"] if c["slot"] == r["slot"]); a = chart_arrays(c); mel = np.load(f"data/feat/{s['id']}.npy", mmap_mode="r"); a = dict(a, t=a["t"] + s["lag"] / 100)
    for name, (t, b, st) in damages(a).items():
        if s["id"] not in heard: m32 = np.asarray(mel, np.float32); heard[s["id"]] = (audible(m32), intensity(m32))
        cr = {**critique(t, b, st, step_audio(mel, np.clip(np.round(t * 100).astype(int), 0, len(mel) - 1))), **music_fit(t, *heard[s["id"]])}
        feats.setdefault(name, []).append([cr.get(k, np.nan) for k in keys] + [r["slot"]])
np.savez(sys.argv[1] if len(sys.argv) > 1 else '/tmp/stress_feats.npz', keys=np.array(keys), ids=np.array([r['id'] for r in rows]), **{k.replace(' ', '_').replace('%', 'pct').replace(',', '').replace('(', '').replace(')', ''): np.array(v, float) for k, v in feats.items()})
