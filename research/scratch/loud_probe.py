"""Does the rhythm writer work out "louder than this song's average"? (NOTEBOOK 11-19, "Plan D".) For every half bar of
every steady-tempo validation song (the human chart's first step to last; its beat grid), a straight-line readout of the
half bar's loudness against its own song (generate.intensity) from (1) the writer's hearing of that half bar alone and
(2) its song-wide listening layers' output, fitted on 4/5 of the songs and scored on the rest. CPU, as the writer runs.
  python research/scratch/loud_probe.py [fill=f10d]          (N=3: a trial)"""
import sys, os, json, pickle
sys.path[:0] = ["src"]
import numpy as np, torch
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import writer
from writer import CTX, S, M
from chart import Grid, TICKS
from generate import intensity, FPS, STYLES
from place import usable
from place3 import PACK_INDEX

meta = json.load(open("runs/meta.json")); meta.update(dict(kv.split("=", 1) for kv in sys.argv[1:]))
d, m = writer.data(meta["fill"]), writer.load(meta["fill"]); P = int(d.get("P", 24)); tk = 96 // P
code, pack = int(np.argmax(d["share"])) + 1, PACK_INDEX.get(meta.get("pack"), 0)
TOLD = {"Easy 3": (1, 3), "Hard 10": (3, 10)}
songs = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == "val" and usable(s)]
songs = [(s, c[0]) for s in songs for c in [sorted((c for c in s["charts"] if c["slot"] < 5), key=lambda c: -c["slot"])] if c and c[0]["n_bpm_changes"] == 0]
songs = songs[:int(os.environ.get("N", len(songs)))]
ten = lambda x: torch.from_numpy(np.ascontiguousarray(x))
rows = {k: [] for k in ("song", "rel", "own", "hear", *TOLD)}
for i, (s, c) in enumerate(songs):
    mel = np.load(f"data/feat/{s['id']}.npy").astype(np.float32); T = len(mel)
    b, t = np.asarray(c["beat"], float)[c["is_step"]], np.asarray(c["t"], float)[c["is_step"]]
    grid = Grid([b[0], b[-1]], [t[0], t[-1]])
    b0 = max(int(np.floor(b[0] / 4)), 0); u0, nu = 2 * b0, 2 * (int(np.floor(b[-1] / 4)) + 1 - b0)
    m40 = np.clip(np.round((mel.reshape(T, 40, 2).mean(2) + 6.0) * (255 / 12.0)), 0, 255).astype(np.uint8)   # as writer.rhythms
    sl = m40[np.clip(np.round(grid.time_at(2.0 * u0 + np.arange(-M, nu * S + M) * (2.0 / S)) * FPS).astype(int), 0, T - 1)[np.arange(nu)[:, None] * S + np.arange(S + 2 * M)[None]]]
    with torch.no_grad():
        x = np.concatenate([np.zeros((1,) + sl.shape[1:], np.uint8), sl]).astype(np.float32)
        table = np.concatenate([m.feat.hear(ten(x[a:a + 128])).numpy() for a in range(0, len(x), 128)])
        lt = np.log2(max(60 * (b[-1] - b[0]) / max(t[-1] - t[0], 1e-3), 20.0) / 150.0)
        for name, (slot, level) in TOLD.items():
            told = dict(slot=[slot], meter=[level], pack=[pack], fam=[STYLES[s["style"]]], code=[code])
            told = {k: ten(np.array(v, np.int64)) for k, v in told.items()} | {"tempo": ten(np.array([lt], np.float32)), "dens": ten(np.array([np.log2(meta["level_nps"][str(level)] / 3.0)], np.float32))}
            out = []
            for a in range(0, nu, CTX):
                w = min(nu - a, CTX); idx = np.zeros(CTX + 1, np.int64); idx[:w] = np.arange(a + 1, a + w + 1); idx[CTX] = a + CTX + 1 if a + CTX < nu else 0
                pos, phase, pad = np.zeros((1, CTX), np.int64), np.zeros((1, CTX), np.int64), np.ones((1, CTX), np.float32)
                pos[0, :w] = np.minimum(np.arange(a, a + w), 255); phase[0, :w] = (u0 + np.arange(a, a + w)) % 8; pad[0, :w] = 0
                e = writer.enc(m, ten(table[idx][None]), torch.zeros(1, CTX, P + 3), ten(pos), ten(phase), told["slot"], told["meter"], told["pack"], told["fam"],
                               told["code"], ten(pad), **{k: told[k] for k in ("tempo", "dens") if hasattr(m, k)})
                out.append(e[0, :w].numpy())
            rows[name].append(np.concatenate(out))
    fr = np.clip(np.round(grid.time_at((192 * b0 + tk * np.arange(nu * P)) / TICKS) * FPS).astype(int), 0, T - 1)   # each position's frame, as writer.rhythms
    rows["rel"].append(intensity(mel)[fr].reshape(nu, P).mean(1)); rows["own"].append(mel.mean(1)[fr].reshape(nu, P).mean(1))
    rows["hear"].append(table[1:]); rows["song"].append(np.full(nu, i))
    if i % 50 == 0:
        print(f"{i + 1}/{len(songs)} songs", flush=True)
R = {k: np.concatenate(v) for k, v in rows.items()}
own = R["own"][:, None]
mean = np.array([R["own"][R["song"] == j].mean() for j in range(len(songs))]); sd = np.array([R["own"][R["song"] == j].std() for j in range(len(songs))])
feats = {"(a) the half bar's own loudness, no song context": own,
         "(b) own loudness + the song's average and spread": np.c_[own, mean[R["song"]], sd[R["song"]], (own[:, 0] - mean[R["song"]]) / (sd[R["song"]] + 1e-6)],
         "(c) (b) for this half bar and the 2 either side (added after the first run)": np.concatenate([np.c_[x, (x - mean[R["song"]]) / (sd[R["song"]] + 1e-6)]
            for x in (np.concatenate([np.pad(o, 2, "edge")[2 + k:len(o) + 2 + k] for o in rows["own"]]) for k in range(-2, 3))] + [np.c_[mean[R["song"]], sd[R["song"]]]], 1),
         "the writer's hearing of the half bar alone (768)": R["hear"], **{f"the listening layers' output, told {k} (256)": R[k] for k in TOLD}}
folds = GroupKFold(n_splits=min(5, len(songs)))
print(f"{len(songs)} songs, {len(R['rel'])} half bars. Share of half-bar loudness differences (against the song's own average) predicted on unseen songs:")
for name, X in feats.items():
    p = cross_val_predict(make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-2, 4, 13))), X, R["rel"], groups=R["song"], cv=folds)
    print(f"  {name:62s} {1 - ((R['rel'] - p) ** 2).sum() / ((R['rel'] - R['rel'].mean()) ** 2).sum():.3f}")
