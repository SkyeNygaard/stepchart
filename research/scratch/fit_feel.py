"""The level a chart FEELS like, from its hardest stretches - nine numbers anyone can evaluate (the browser too):
level = w . [x, x^2, 1], x = (log busiest 8 s rate, log busiest 30 s rate, log longest fast run, share of steps on 16ths).
Fitted by least squares on the official arcade training charts whose modern level is known (level 0 = "unknown" left
out: 505 of 5,068 - the tree estimator used on 11-16 until 11 pm was trained WITH them as zeros and read about 10% low).
-> runs/feel.json   python research/scratch/fit_feel.py"""
import sys, json, numpy as np
sys.path[:0] = ["src", "research/scratch"]
from label_check import human
from generate import feel_level

D = {k: human(k) for k in ("train", "val", "test")}; D = {k: (X[y >= 1], y[y >= 1]) for k, (X, y) in D.items()}
G = lambda X: (lambda F: np.c_[F, F ** 2, np.ones(len(F))])(np.c_[np.log(X[:, :3]), X[:, 3]])
w = np.linalg.lstsq(G(D["train"][0]), D["train"][1], rcond=None)[0]
for k in ("val", "test"):
    X, y = D[k]; e = np.abs(G(X) @ w - y)
    print(f"{k}: {len(y)} charts, typical miss {np.median(e):.2f} levels, 90% within {np.percentile(e, 90):.2f}; levels 1-5 / 6-9 / 10-13 / 14+: " + " / ".join(f"{np.median(e[(y >= a) & (y <= b)]):.2f}" for a, b in ((1, 5), (6, 9), (10, 13), (14, 19))) + f"; mean error {np.mean(G(X) @ w - y):+.2f}")
t = np.arange(0, 60, 0.25); six = np.zeros(len(t), bool)                     # the generator's own function gives the same number as the fit
from label_check import feats
assert abs(feel_level(t, six, w) - float((G(np.array([feats(t, six)])) @ w)[0])) < 1e-9
json.dump({"w": [round(float(x), 5) for x in w]}, open("runs/feel.json", "w")); print("runs/feel.json:", json.load(open("runs/feel.json"))["w"])
