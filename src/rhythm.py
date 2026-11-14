"""Rhythm with memory: choose the steps one after another, each choice knowing the earlier ones.

The timing model (place3.py) scores every moment on its own. Human charts are not like that: whether a step is
written depends a lot on what the chart did half a beat, a beat, a bar, four bars ago (README, Results 7). This module
is a small second stage: it walks through the timing model's candidate steps in order and decides each one from
  - fixed things: the timing model's confidence here and a few beats/bars back, position in the beat and bar,
    difficulty / level / chart family, how loud and how far into the song we are;
  - its own history: did I step 1/2, 1, 2, 4, 8, 16 beats ago; beats since my last step; my steps in the last 2 and 8 s.
(Also tried and removed: telling it how long its current unbroken run has lasted. Its runs stayed twice as long as human
ones. README, "What did not work".)
(Also tried: looking back at the same spot in the earlier bar that sounds most alike. Slightly more repetition, slightly
lower score, no difference in whole charts - removed. README, "What did not work".)
A single number added to every decision ("bias") makes the whole chart busier or sparser.

  python src/rhythm.py [file]     fit on validation songs (three rounds, see below), test free-running on the benchmark,
                                  save to the file (default runs/rhythm.pkl)
"""
import json, pathlib, pickle, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np

OFFS = (0.5, 1, 2, 4, 8, 16)          # beats back
NDYN = len(OFFS) + 4


def beat_axis(beats, T):
    """Frame number <-> tracked-beat number, continued past both ends at the median beat length."""
    b = np.asarray(beats, float) * 100
    if len(b) < 4:
        b = np.arange(0, T, 50.0)
    per = float(np.median(np.diff(b)))
    b = np.concatenate([b[0] - per * np.arange(64, 0, -1), b, b[-1] + per * np.arange(1, 65)])
    n = np.arange(len(b)) - 64.0
    return (lambda f: np.interp(f, b, n)), (lambda k: np.interp(k, n, b))


def fixed(prob, idx, st, beats, downs, mel, slot, level, style):
    """Everything about each candidate that does not depend on which steps get chosen.
    Returns (features [n, k], frame that lies OFFS beats before each candidate [n, 6] (negative = before the song),
    position of each candidate in tracked beats [n])."""
    from chart import onset_strength
    T = len(prob); to_beat, to_frame = beat_axis(beats, T)
    bpos = to_beat(idx)
    off = np.stack([np.round(to_frame(bpos - o)) for o in OFFS], 1).astype(np.int64)
    near = np.maximum.reduce([np.roll(prob, d) for d in (-2, -1, 0, 1, 2)])
    past = np.where(off >= 0, near[np.clip(off, 0, T - 1)], 0.0)
    mass = np.zeros(T + 1); mass[idx + 1] = st; mass = np.cumsum(mass)                 # mass[k] = candidate strength before frame k
    span = lambda sec: mass[np.clip(idx - 2, 0, T)] - mass[np.clip(idx - 2 - int(sec * 100), 0, T)]
    d = to_beat(np.asarray(downs, float) * 100) if len(downs) else np.zeros(1)
    bar = (bpos - d[np.clip(np.searchsorted(d, bpos + 1e-3, side="right") - 1, 0, len(d) - 1)]) % 4
    gap = np.diff(idx, prepend=idx[0] - 400, append=idx[-1] + 400) / 100
    s = np.clip(st, 1e-4, 1 - 1e-4)
    on = onset_strength(mel); on = (on - on.mean()) / (on.std() + 1e-6)
    lvl = np.asarray(mel, np.float32).mean(1); cs = np.concatenate([[0], np.cumsum(lvl)])
    energy = (cs[np.clip(idx + 400, 0, T)] - cs[np.clip(idx - 400, 0, T)]) / np.maximum(np.clip(idx + 400, 0, T) - np.clip(idx - 400, 0, T), 1)
    energy = (energy - lvl.mean()) / (lvl.std() + 1e-6)
    wave = lambda x, k: [np.sin(2 * np.pi * k * x), np.cos(2 * np.pi * k * x)]
    X = np.stack([np.log(s / (1 - s)), np.full(len(idx), slot), np.full(len(idx), level), *(np.full(len(idx), float(style == k)) for k in range(4)),
                  *wave(bpos % 1, 1), *wave(bpos % 1, 2), *wave(bar / 4, 1), *past.T, span(2), span(8), np.log(gap[:-1]), np.log(gap[1:]),
                  np.maximum.reduce([np.roll(on, k) for k in (-2, -1, 0, 1, 2)])[np.clip(idx, 0, len(on) - 1)], energy, idx / T], 1)
    return X.astype(np.float32), off, bpos


def history(idx, off, bpos, steps, T, to_beat):
    """The history part of the features when the chosen steps are known in advance (training: the human's steps)."""
    mark = np.zeros(T + 3, bool); steps = np.asarray(steps, int); mark[np.clip(steps, 0, T)] = True
    near = np.maximum.reduce([np.roll(mark, d) for d in (-2, -1, 0, 1, 2)]); cs = np.concatenate([[0], np.cumsum(mark)])
    was = np.where(off >= 0, near[np.clip(off, 0, T)], False)
    prev = np.searchsorted(steps, idx - 2) - 1                                         # last step at least 3 frames earlier
    gap = np.where(prev >= 0, np.minimum(bpos - to_beat(steps[np.clip(prev, 0, None)]), 16.0), 16.0)
    count = lambda sec: cs[np.clip(idx - 2, 0, T)] - cs[np.clip(idx - 2 - int(sec * 100), 0, T)]
    return np.concatenate([was, np.stack([gap, np.log(np.maximum(gap, 1 / 48)), count(2), count(8)], 1)], 1).astype(np.float32)


def fit(X, y, seed=0):
    """Boosted trees (scikit-learn). On left-out songs they beat a small neural network here (error 0.326 against 0.334)
    and, unlike it, do not get worse when given features that carry nothing. Returns a function rows -> scores (log-odds)."""
    from sklearn.ensemble import HistGradientBoostingClassifier
    return HistGradientBoostingClassifier(max_iter=200, learning_rate=0.1, max_leaf_nodes=31, l2_regularization=1.0, random_state=seed).fit(X, y).decision_function


def tree_arrays(model):
    """A fitted two-class HistGradientBoostingClassifier as plain numpy arrays: all trees' nodes one after another, child
    numbers counted across the whole stack, and every leaf its own left and right child, so that walking each tree one
    level down at a time leaves finished trees where they are (tree_net). Saved by src/export_onnx.py as rhythm.npz."""
    trees = [p[0].nodes for p in model._predictors]
    nodes = np.concatenate(trees); start = np.cumsum([0] + [len(t) for t in trees[:-1]])
    off, me, leaf = np.repeat(start, [len(t) for t in trees]), np.arange(len(nodes)), nodes["is_leaf"].astype(bool)
    assert len(model._baseline_prediction.ravel()) == 1 and not nodes["is_categorical"].any(), "only two classes, numeric splits"
    return dict(feat=nodes["feature_idx"].astype(np.int64), thr=nodes["num_threshold"].astype(np.float64),
                nan_left=nodes["missing_go_to_left"].astype(bool), left=np.where(leaf, me, nodes["left"] + off),
                right=np.where(leaf, me, nodes["right"] + off), value=nodes["value"].astype(np.float64), root=start.astype(np.int64),
                depth=np.int64(nodes["depth"].max()), base=np.float64(model._baseline_prediction.ravel()[0]), width=np.int64(model.n_features_in_))


def tree_net(a):
    """tree_arrays -> function rows [B, k] -> scores [B] (log-odds), the same numbers as scikit-learn's decision_function
    with numpy alone (so it also runs in the browser) and about 40x faster on the handful of rows decode() asks about,
    because all trees are walked at once instead of one row and one tree at a time."""
    feat, thr, nan_left, L, R, value, root = (a[k] for k in ("feat", "thr", "nan_left", "left", "right", "value", "root"))
    depth, base, width = int(a["depth"]), float(a["base"]), int(a["width"])

    def net(x):
        assert x.shape[1] == width, f"rows have {x.shape[1]} features, the trees were fitted on {width}"     # as scikit-learn checks
        x = np.asarray(x, np.float64); rows = np.arange(len(x))[:, None]; node = np.broadcast_to(root, (len(x), len(root)))
        for _ in range(depth):
            v = x[rows, feat[node]]
            node = np.where((v <= thr[node]) | (np.isnan(v) & nan_left[node]), L[node], R[node])     # a missing value goes
        return value[node].sum(1) + base                                                          # the way training chose
    return net


def decode(net, X, off, bpos, idx, T, bias, strict=None, bar=0.0, shift=None):
    """Walk through the candidates in time order. bias [B]: B charts are decided side by side, one per bias value.
    strict [n]: candidates that may only be chosen if they clear the ordinary bar (score + bar >= 0) whatever the bias -
    used for moments where nothing audibly starts. shift [n]: added to each candidate's score (a taste dial, e.g. "follow
    the vocals").
    (Tried and removed: deciding candidates by weighted chance - per step, as a habit per bar position, per section.
    Every version made the charts easier to tell from human ones. README, Results 11.)
    Returns (chosen [B, n], the decision scores [B, n])."""
    try:                                                         # only scikit-learn's own predictor (training) uses threads;
        from threadpoolctl import threadpool_limits              # the browser has neither
        limit = threadpool_limits(1)                             # a handful of rows per call: threads only add overhead
    except ImportError:
        limit = None
    bias = np.atleast_1d(np.asarray(bias, np.float32)); B, n = len(bias), len(idx)
    near = np.zeros((B, T + 6), bool); exact = np.zeros((B, T + 6), np.int16); last = np.full(B, -1e9)
    k0 = X.shape[1] + len(OFFS)
    chosen = np.zeros((B, n), bool); score = np.zeros((B, n), np.float32); rows = np.arange(B)
    x = np.zeros((B, X.shape[1] + NDYN), np.float32)
    for i in range(n):
        f = int(idx[i]); o = off[i]
        x[:, :X.shape[1]] = X[i]
        x[:, X.shape[1]:X.shape[1] + len(OFFS)] = np.where(o >= 0, near[:, np.clip(o, 0, T)], False)
        gap = np.minimum(bpos[i] - last, 16.0)
        x[:, k0] = gap; x[:, k0 + 1] = np.log(np.maximum(gap, 1 / 48))
        x[:, k0 + 2] = exact[:, max(f - 202, 0):max(f - 2, 0)].sum(1); x[:, k0 + 3] = exact[:, max(f - 802, 0):max(f - 2, 0)].sum(1)
        z = net(x) + (shift[i] if shift is not None else 0.0); score[:, i] = z
        pick = z + bias >= 0
        if strict is not None and strict[i]:
            pick &= z + bar >= 0
        chosen[:, i] = pick
        r = rows[pick]
        if len(r):
            near[r, max(f - 2, 0):f + 3] = True; exact[r, f] = 1; last[r] = bpos[i]
    if limit:
        limit.restore_original_limits()
    return chosen, score


def load(path="runs/rhythm.pkl"):
    """(predictor rows -> scores, info) where info["bias"] maps difficulty slot -> bias. A .pkl is the trained
    scikit-learn model; a .npz (src/export_onnx.py) holds the same trees as numpy arrays and needs no scikit-learn."""
    if str(path).endswith(".npz"):
        a = dict(np.load(path))
        return tree_net(a), {"bias": dict(enumerate(a.pop("bias").tolist()))}
    d = pickle.load(open(path, "rb"))
    return tree_net(tree_arrays(d["model"])), d


def demo():
    """Stepping through a chart with the decisions forced must show the predictor exactly the history computed in one go."""
    rng = np.random.default_rng(0); T = 6000
    idx = np.sort(rng.choice(np.arange(10, T - 10, 3), 400, replace=False)); st = rng.uniform(0.05, 0.9, 400).astype(np.float32)
    prob = np.zeros(T, np.float32); prob[idx] = st
    beats = np.arange(0.3, 60, 0.5); X, off, bpos = fixed(prob, idx, st, beats, beats[::4], rng.normal(2, 1, (T, 80)).astype(np.float32), 2, 9, 0)
    steps = idx[rng.random(400) < 0.5]; H = history(idx, off, bpos, steps, T, beat_axis(beats, T)[0]); seen = []
    def spy(x):
        seen.append(x[0, X.shape[1]:].copy()); return np.full(len(x), 1.0 if idx[len(seen) - 1] in steps else -1.0, np.float32)
    chosen, _ = decode(spy, X, off, bpos, idx, T, [0.0])
    assert (idx[chosen[0]] == steps).all() and np.abs(np.array(seen) - H).max() < 1e-3
    # the numpy tree walk gives scikit-learn's scores, missing values included
    Xr = rng.normal(0, 1, (3000, 5)); yr = Xr[:, 0] + Xr[:, 1] * Xr[:, 2] > 0; Xr[rng.random(Xr.shape) < 0.05] = np.nan
    sk = fit(Xr[:2000], yr[:2000])
    assert np.abs(tree_net(tree_arrays(sk.__self__))(Xr[2000:]) - sk(Xr[2000:])).max() < 1e-9
    print("rhythm.py self-check passed")


def load_charts():
    """Every validation and test chart with the timing model's cached output (runs/v3/probs_level.pkl): candidates,
    fixed features, the human's steps, and what the timing model alone would write with the benchmark's cut-offs."""
    from place import onset_frames, peaks, STYLES
    S = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
    P = pickle.load(open("runs/v3/probs_level.pkl", "rb"))
    thr = {int(k): v for k, v in json.load(open("runs/v3/bench_level.json"))["thresholds"].items()}
    charts, mels = {}, {}
    for k in sorted(P):
        s = S.get(k[1])
        if s is None or k[2] > 4 or s.get("q", 1) <= 0:
            continue
        c = next(c for c in s["charts"] if c["slot"] == k[2]); p = P[k].astype(np.float32)
        idx, st = peaks(p, 0.02); ref = onset_frames(s, c)
        if len(idx) < 8 or len(ref) < 8:
            continue
        if k[1] not in mels:
            mels = {k[1]: np.load(f"data/feat/{k[1]}.npy").astype(np.float32)}       # keep one song in memory at a time
        b = np.load(f"data/beats/{k[1]}.npz"); T = len(p); to_beat, _ = beat_axis(b["beats"], T)
        X, off, bpos = fixed(p, idx, st, b["beats"], b["downbeats"], mels[k[1]], k[2], min(c.get("level", c["meter"]), 20), STYLES[s["style"]])
        charts[k] = dict(X=X, off=off, bpos=bpos, idx=idx, T=T, ref=ref, y=np.array([np.abs(ref - i).min() <= 2 for i in idx]),
                         H=history(idx, off, bpos, ref, T, to_beat), base=idx[st >= thr[k[2]]], to_beat=to_beat)
    return charts, S


if __name__ == "__main__":
    demo()
    from place import prf
    from packs import POP_PACKS
    dest = sys.argv[1] if len(sys.argv) > 1 else "runs/rhythm.pkl"
    charts, S = load_charts()
    bench_ids = set(json.load(open("data/benchmark_test_ids.json")))
    val = [k for k in charts if k[0] == "val"]; test = [k for k in charts if k[0] == "test"]
    songs = sorted({k[1] for k in val}); fold = dict(zip(songs, np.random.default_rng(0).integers(0, 3, len(songs))))
    print(f"{len(val)} validation charts ({len(songs)} songs), {len(test)} test charts", flush=True)
    err = lambda z, y: float(np.mean(np.maximum(z, 0) - z * y + np.log1p(np.exp(-np.abs(z)))))
    f1 = lambda k, est: prf(charts[k]["ref"], est)[2]
    BIAS = np.linspace(-1.5, 1.5, 13).astype(np.float32)
    # Training rows: every candidate of every validation chart, once per "history". Round 0 knows only the human's
    # history. A predictor fitted on that leans on a history it will not have when it runs alone (its own mistakes feed
    # back), so after each round the charts it wrote on its own - always for songs it was not fitted on - are added as
    # further histories, with the human's steps still the answer. It then learns how far to trust itself.
    hist = {k: [charts[k]["H"]] for k in val}
    stack = lambda ks: (np.concatenate([np.concatenate([charts[k]["X"], h], 1) for k in ks for h in hist[k]]), np.concatenate([charts[k]["y"] for k in ks for _ in hist[k]]))
    for rnd in range(3):
        free = {}
        for f in range(3):
            tr, te = [k for k in val if fold[k[1]] != f], [k for k in val if fold[k[1]] == f]
            net = fit(*stack(tr))
            for k in te:
                c = charts[k]; free[k] = decode(net, c["X"], c["off"], c["bpos"], c["idx"], c["T"], BIAS)[0]
        best = {sl: int(np.argmax([np.mean([f1(k, charts[k]["idx"][free[k][j]]) for k in val if k[2] == sl]) for j in range(len(BIAS))])) for sl in range(5)}
        v_free = np.mean([f1(k, charts[k]["idx"][free[k][best[k[2]]]]) for k in val]); v_base = np.mean([f1(k, charts[k]["base"]) for k in val])
        print(f"round {rnd}: validation, running on its own decisions: F1 {v_free:.4f} (timing model with its cut-offs: {v_base:.4f}); biases {[float(BIAS[best[sl]]) for sl in range(5)]}", flush=True)
        for k in val:                                           # its own chart for this song becomes one more history to learn from
            c = charts[k]; hist[k].append(history(c["idx"], c["off"], c["bpos"], c["idx"][free[k][best[k[2]]]], c["T"], c["to_beat"]))
    for k in val:
        hist[k] = hist[k][:-1]                                  # the final fit uses the same histories as the last round scored above
    net = fit(*stack(val))
    out = {}
    for k in test:
        c = charts[k]; out[k] = c["idx"][decode(net, c["X"], c["off"], c["bpos"], c["idx"], c["T"], BIAS[best[k[2]]])[0][0]]
    groups = {"official": [k for k in test if k[1] in bench_ids and S[k[1]].get("gold")], "benchmark": [k for k in test if k[1] in bench_ids],
              "pop": [k for k in test if S[k[1]]["pack"] in POP_PACKS]}
    for g, ks in groups.items():
        print(f"test, {g:9s} ({len(ks)} charts): with memory {np.mean([f1(k, out[k]) for k in ks]):.4f}   timing model alone {np.mean([f1(k, charts[k]['base']) for k in ks]):.4f}   "
              + "  ".join(f"{n} {np.mean([f1(k, out[k]) for k in ks if k[2] == sl]):.3f}/{np.mean([f1(k, charts[k]['base']) for k in ks if k[2] == sl]):.3f}" for sl, n in enumerate(["Beg", "Easy", "Med", "Hard", "Chal"])), flush=True)
    pickle.dump({"model": net.__self__, "bias": {sl: float(BIAS[best[sl]]) for sl in range(5)}, "trained_on": "validation songs, v3 level mode, own-history rounds"}, open(dest, "wb"))
    pickle.dump(out, open(dest.replace(".pkl", "_test_steps.pkl"), "wb"))
    print("saved", dest)
