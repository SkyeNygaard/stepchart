"""Which of the freeze-length model's inputs carry it? The same network trained with groups of inputs blanked.
Held-out surprise per freeze (lower is better)."""
import sys, numpy as np, torch, torch.nn as nn, torch.nn.functional as F
sys.path.insert(0, "src"); import holdlen
(X, Y, Wt), (Xv, Yv, _) = holdlen.rows("train"), holdlen.rows("val")
X, Y, Wt, Xv, Yv = map(torch.from_numpy, (X, Y, Wt, Xv, Yv)); r = lambda a, b: list(range(a, b))
V = {"everything": [], "without the chart's previous freezes": r(145, 229), "only the next step's distance (not the three after)": r(40, 120) + r(121, 124),
     "without any distance to coming steps": r(0, 124), "without tempo, difficulty, level, chart family": r(133, 144), "without place in the beat and bar": r(125, 133)}
for name, cols in V.items():
    torch.manual_seed(0); keep = torch.ones(holdlen.NIN); keep[cols] = 0
    net = nn.Sequential(nn.Linear(holdlen.NIN, 256), nn.GELU(), nn.Dropout(0.1), nn.Linear(256, 256), nn.GELU(), nn.Dropout(0.1), nn.Linear(256, 40))
    opt = torch.optim.AdamW(net.parameters(), 2e-3, weight_decay=0.01); sched = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, total_steps=8 * (len(X) // 1024 + 1)); best = 9e9
    for ep in range(8):
        net.train(); perm = torch.randperm(len(X))
        for k in range(0, len(X), 1024):
            b = perm[k:k + 1024]; loss = (F.cross_entropy(net(X[b] * keep), Y[b], reduction="none") * Wt[b]).sum() / Wt[b].sum(); opt.zero_grad(); loss.backward(); opt.step(); sched.step()
        net.eval()
        with torch.no_grad(): best = min(best, float(F.cross_entropy(net(Xv * keep), Yv)))
    print(f"  {name:52s} {best:.3f}", flush=True)
