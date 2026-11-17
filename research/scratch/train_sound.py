"""Does the rhythm network do better when it hears the music itself, and can it do without the timing network?
(NOTEBOOK 11-17; Skye's questions.) b11s's recipe on data/bars24hs (prep_sound.py), three ways:
   base  the three inputs b11s has per position (the control: it must land where b11s did - 71.2% exact, 2.83 choices)
   plus  those and the sound (24 more per position: 12 pitch bands, how loud and how fast rising)
   only  the sound alone - no timing network's opinion, no loudness-rise curve, no "a sound starts here" flag:
         the two stages merged, in the cheapest form
   blind nothing about the sound at all (three inputs, all zero): how far the human's earlier half bars, the easier
         chart and the sounds-alike pointer carry it on their own - the floor the other three are read against
After training, the best round on the validation charts (model alone, human bar lines, shown the human's earlier half
bars): as trained, and with the easier chart hidden (how a song's first level is written); each also for the half bars
whose rhythm differs from the one before (where something in the music changed).
  python research/scratch/train_sound.py <name> <base|plus|only|blind> [steps]"""
import sys, os
mode = sys.argv.pop(2); assert mode in ("base", "plus", "only", "blind")
os.environ["DATA"] = "data/bars24hs"; sys.argv[2:2] = ["none", "sound"]         # what train_aim reads: name, aim, flags
sys.path[:0] = ["src", "research/scratch"]
import argparse, numpy as np, torch, torch.nn.functional as F, bars, train_aim as TA
bars.SCALE = {"base": bars.SCALE[:3], "blind": bars.SCALE[:3], "plus": np.r_[bars.SCALE[:3], np.ones(24, np.float32)], "only": np.ones(24, np.float32)}[mode].astype(np.float32); KEEP = {}

def more(tr, va, P):
    for r in tr + va: r["feats"] = r["feats"][..., :3] if mode == "base" else r["feats"][..., 3:] if mode == "only" else np.zeros_like(r["feats"][..., :3]) if mode == "blind" else r["feats"]
    TA.more(tr, va, P); KEEP["va"] = va

torch.manual_seed(0)
bars.train(argparse.Namespace(name=TA.name, grid=24, styles_from="b1", link=True, steps=TA.steps, batch=64, lr=5e-4, device=os.environ.get("DEV", "mps"), train_on="train", no_dd=True, channels=None, more=more))
stock = dict(np.load(f"runs/{TA.name}/stock.npz")); np.savez(f"runs/{TA.name}/stock.npz", **stock, pointer="sound")
dev = torch.device(os.environ.get("DEV", "mps")); model, ck = bars.load_model(TA.name, dev); V = len(ck["vocab"]); va = KEEP["va"]

def score(hide):
    tot = np.zeros(5)                                              # loss, right, half bars; right and half bars where the rhythm changes
    for i in range(0, len(va), 128):
        cols = [[] for _ in range(13)]
        for r in va[i:i + 128]:
            if hide: r = dict(r, below=np.concatenate([np.zeros_like(r["below"][:, :27]), r["below"][:, 27:]], 1))      # the easier chart: 24 positions + 3
            n = len(r["tok"]); m = min(bars.CTX, n); x = bars.inputs(r, r["tok"], V, 0, m); pad = lambda z, v=0: np.concatenate([z, np.full((bars.CTX - m,) + z.shape[1:], v, z.dtype)])
            vals = [pad(x[0]), pad(x[1]), pad(x[2], V + 1), pad(x[3]), pad(x[4]), pad(x[5]), r["slot"], r["meter"], r["pack"], r["style"], r["code"], pad(r["tok"][:m]), pad(np.ones(m, np.float32))]
            for c_, v_ in zip(cols, vals): c_.append(v_)
        b = [torch.from_numpy(np.stack(c_) if isinstance(c_[0], np.ndarray) else np.array(c_, np.int64)).to(dev) for c_ in cols]
        with torch.no_grad():
            logit = model(*b[:11]); ce = F.cross_entropy(logit.transpose(1, 2), b[11], reduction="none"); hit = (logit.argmax(-1) == b[11]).float(); ch = b[12] * (b[11] != b[1]).float()
        tot += [(ce * b[12]).sum().item(), (hit * b[12]).sum().item(), b[12].sum().item(), (hit * ch).sum().item(), ch.sum().item()]
    return f"choices per half bar {np.exp(tot[0] / tot[2]):.3f}, exact rhythm {100 * tot[1] / tot[2]:.2f}% | where the rhythm changes ({100 * tot[4] / tot[2]:.0f}% of half bars): exact {100 * tot[3] / tot[4]:.2f}%"
print(f"FINAL {mode} (best round {ck['step']}), {len(va)} validation charts, as trained: {score(False)}")
print(f"FINAL {mode}, the easier chart hidden: {score(True)}", flush=True)
