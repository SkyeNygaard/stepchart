"""Add-on test: does a richer description of the sound tell us something about where humans step that timing model
v3 does not already know?

  python src/probe.py [device] [kinds, e.g. none,hpss,rhythm,whisper,stems,all]

For each description (src/hear.py) a small network is trained that sees v3's output for a chart plus that description
and outputs a corrected step probability. "none" is the same network with no extra description - the fair baseline,
because even a blind add-on can tidy v3's output a little.

Everything happens on songs v3 never trained on:
  - validation songs, 3 rounds: train the add-on on two thirds of the songs, score it on the remaining third
  - then train on all validation songs and score once on the test songs (gold / benchmark / pop)
Scores: F1 within 20 ms with one threshold per difficulty (tuned on the validation rounds), and the error the add-on
is trained on (lower is better; more sensitive than F1).
"""
import json, pathlib, pickle, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
from place import onset_frames, peaks, prf
from packs import POP_PACKS

DIMS = {"hpss": 42, "rhythm": 64, "whisper": 64, "stems": 88}
RATE = {"hpss": 100, "rhythm": 50, "whisper": 50, "stems": 100}
WIN = 4096


class AddOn(nn.Module):
    def __init__(self, d_x, h=64):
        super().__init__()
        self.net = nn.Sequential(nn.Conv1d(6 + d_x, h, 9, padding=4), nn.ReLU(), nn.Conv1d(h, h, 9, padding=8, dilation=2), nn.ReLU(),
                                 nn.Conv1d(h, h, 9, padding=16, dilation=4), nn.ReLU(), nn.Conv1d(h, h, 9, padding=32, dilation=8), nn.ReLU())
        self.out = nn.Conv1d(h, 1, 5, padding=2)
        nn.init.zeros_(self.out.weight); nn.init.zeros_(self.out.bias)      # starts out as "leave v3's answer alone"

    def forward(self, inp):                                             # inp [B, 6 + d_x, T]; channel 0 is v3's logit
        return inp[:, 0] + self.out(self.net(inp)).squeeze(1)


def features(sid, kinds, T):
    out = []
    for k in kinds:
        x = np.load(f"data/hear/{k}/{sid}.npy")
        if RATE[k] == 50:
            x = np.repeat(x, 2, axis=0)
        x = x[:T] if len(x) >= T else np.concatenate([x, np.zeros((T - len(x), x.shape[1]), x.dtype)])
        out.append(x)
    return np.concatenate(out, 1) if out else np.zeros((T, 0), np.float16)


def run(kinds, charts, X, train_keys, test_keys, dev, steps=500, seed=0):
    """Train on train_keys, return corrected logits for test_keys."""
    torch.manual_seed(seed); rng = np.random.default_rng(seed)
    model = AddOn(sum(DIMS[k] for k in kinds)).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=0.01)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, total_steps=steps, pct_start=0.1)
    def window(k, a=None):
        c = charts[k]; T = len(c["logit"])
        a = int(rng.integers(0, max(T - WIN, 0) + 1)) if a is None else a
        n = min(WIN, T - a)
        inp = np.zeros((6 + X[k[1]].shape[1], WIN), np.float32)
        inp[0, :n] = c["logit"][a:a + n]; inp[1 + min(k[2], 4), :n] = 1; inp[6:, :n] = X[k[1]][a:a + n].T
        y = np.zeros(WIN, np.float32); w = np.zeros(WIN, np.float32); w[:n] = 1
        on = c["ref"] - a
        for off, v in ((-1, 0.25), (1, 0.25), (0, 1.0)):
            j = on + off; j = j[(j >= 0) & (j < n)]; y[j] = np.maximum(y[j], v)
        return inp, y, w
    for step in range(steps):
        batch = [window(train_keys[i]) for i in rng.integers(0, len(train_keys), 32)]
        inp, y, w = (torch.from_numpy(np.stack(z)).to(dev) for z in zip(*batch))
        loss = (F.binary_cross_entropy_with_logits(model(inp), y, reduction="none") * w).sum() / w.sum()
        opt.zero_grad(); loss.backward(); opt.step(); sched.step()
    model.eval(); out = {}
    with torch.no_grad():
        for k in test_keys:
            T = len(charts[k]["logit"])
            inp = np.zeros((1, 6 + X[k[1]].shape[1], T), np.float32)
            inp[0, 0] = charts[k]["logit"]; inp[0, 1 + min(k[2], 4)] = 1; inp[0, 6:] = X[k[1]].T
            out[k] = model(torch.from_numpy(inp).to(dev))[0].cpu().numpy()
    return out


def bce(logit, ref):
    y = np.zeros(len(logit), np.float32)
    for off, v in ((-1, 0.25), (1, 0.25), (0, 1.0)):
        j = ref + off; j = j[(j >= 0) & (j < len(y))]; y[j] = np.maximum(y[j], v)
    return float(np.mean(np.maximum(logit, 0) - logit * y + np.log1p(np.exp(-np.abs(logit)))))


if __name__ == "__main__":
    dev = torch.device(sys.argv[1] if len(sys.argv) > 1 else "cpu")
    variants = (sys.argv[2] if len(sys.argv) > 2 else "none,hpss,rhythm,whisper,stems,all").split(",")
    torch.set_num_threads(8)
    S = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
    bench = set(json.load(open("data/benchmark_test_ids.json")))
    P = pickle.load(open("runs/v3/probs_level.pkl", "rb"))
    used = [k for k in DIMS if k in variants]              # "all" = the descriptions named in this run; every variant is scored on the same charts:
    have = lambda sid: all((pathlib.Path("data/hear") / k / f"{sid}.npy").exists() for k in used)   # those with every description in play
    charts = {}
    for k, p in P.items():
        s = S.get(k[1])
        if s is None or s.get("q", 1) <= 0 or not have(k[1]) or k[2] > 4:
            continue
        p = np.clip(p.astype(np.float32), 1e-5, 1 - 1e-5)
        charts[k] = {"logit": np.log(p / (1 - p)), "ref": onset_frames(s, next(c for c in s["charts"] if c["slot"] == k[2]))}
    val = sorted(k for k in charts if k[0] == "val"); test = sorted(k for k in charts if k[0] == "test")
    groups = {"gold": [k for k in test if k[1] in bench and S[k[1]].get("gold")], "benchmark": [k for k in test if k[1] in bench],
              "pop": [k for k in test if S[k[1]]["pack"] in POP_PACKS], "val pop": [k for k in val if S[k[1]]["pack"] in POP_PACKS],
              "val other": [k for k in val if S[k[1]]["pack"] not in POP_PACKS]}
    songs = sorted({k[1] for k in val}); rng = np.random.default_rng(0); fold = {sid: int(i) for sid, i in zip(songs, rng.integers(0, 3, len(songs)))}
    print(f"{len(val)} validation charts ({len(songs)} songs), {len(test)} test charts; device {dev}", flush=True)
    grid = np.arange(0.05, 0.9, 0.0125)
    sig = lambda z: 1 / (1 + np.exp(-z))
    results = {}
    for name in variants:
        kinds = used if name == "all" else [] if name == "none" else [name]
        X = {sid: features(sid, kinds, len(next(c for kk, c in charts.items() if kk[1] == sid)["logit"])) for sid in {k[1] for k in charts}}
        oof = {}
        for f in range(3):
            oof.update(run(kinds, charts, X, [k for k in val if fold[k[1]] != f], [k for k in val if fold[k[1]] == f], dev))
        pk = {k: peaks(sig(oof[k]), 0.02) for k in val}
        thr = {sl: grid[int(np.argmax([np.mean([prf(charts[k]["ref"], pk[k][0][pk[k][1] >= t])[2] for k in val if k[2] == sl]) for t in grid]))] for sl in range(5)}
        f_val = {k: prf(charts[k]["ref"], pk[k][0][pk[k][1] >= thr[k[2]]])[2] for k in val}
        full = run(kinds, charts, X, val, test, dev)
        f_test = {}
        for k in test:
            idx, st = peaks(sig(full[k]), 0.02); f_test[k] = prf(charts[k]["ref"], idx[st >= thr[k[2]]])[2]
        r = {"val_f1": float(np.mean(list(f_val.values()))), "val_err": float(np.mean([bce(oof[k], charts[k]["ref"]) for k in val])),
             "test_err": float(np.mean([bce(full[k], charts[k]["ref"]) for k in groups["benchmark"]]))}
        for g, ks in groups.items():
            r[g] = float(np.mean([(f_test if g in ("gold", "benchmark", "pop") else f_val)[k] for k in ks])) if ks else float("nan")
        results[name] = r
        print(f"{name:8s} validation rounds: F1 {r['val_f1']:.4f} (pop {r['val pop']:.4f}, other {r['val other']:.4f}), error {r['val_err']:.5f} | "
              f"test: gold {r['gold']:.4f} benchmark {r['benchmark']:.4f} pop {r['pop']:.4f}, error {r['test_err']:.5f}", flush=True)
    raw_val = float(np.mean([bce(charts[k]["logit"], charts[k]["ref"]) for k in val]))
    print(f"for reference, v3 untouched: validation error {raw_val:.5f}")
    json.dump(results, open("runs/probe_hear.json", "w"), indent=1)
