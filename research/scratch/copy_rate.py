"""Capacity check for "repeated sounds get repeated rhythms": shown the HUMAN chart so far (as in its training), does
the half-bar model give the rhythm of a half-bar's twin (the earlier half-bar it sounds most like) the chance human
charts give it? If yes, the model knows when to repeat and loses it only when writing from its own output.
  python copy_rate.py [model=b5]"""
import sys, pickle, numpy as np, torch
sys.path.insert(0, "src")
import bars, critic, halfbar
name = sys.argv[1] if len(sys.argv) > 1 else "b5"
rows = pickle.load(open("data/bars48/val.pkl", "rb")); ok = lambda r: np.mean(np.asarray(r["pat"]) >= 0) > 0.9 and len(r["pat"]) >= 16
songs = sorted({r["song"] for r in rows}); good = [s for s in songs if all(ok(r) for r in rows if r["song"] == s)]; keep = set(good[1::2][:110]); rows = [r for r in rows if r["song"] in keep]
model, ck, R, chart = critic.alone(name, rows, "cpu"); V = len(ck["vocab"]); P = ck["P"]; tok_of = {int(k): i for i, k in enumerate(ck["vocab"])}; CTX = (2 if P == 24 else 1) * bars.CTX
by_song = {}
for i, r in enumerate(R): by_song.setdefault(r["song"], []).append(i)
lower = {}
for ix in by_song.values():
    ix = sorted(ix, key=lambda i: R[i]["meter"])
    for a, b in zip(ix[:-1], ix[1:]): lower[b] = a
out = []                                                         # per half-bar with a twin: (hard?, alike, human copied?, model's chance of the twin's rhythm, model's chance of what the human wrote, second half?, first half copied?)
with torch.no_grad():
    for i, r0 in enumerate(R):
        pat = np.asarray(r0["pat"]); tok = np.array([tok_of.get(int(x), 0) if x >= 0 else 0 for x in pat], np.int64)
        code = bars.style_code(pat, r0["slot"], ck["styles"], P)
        r = chart(i, code, None if i not in lower else (lower[i], np.maximum(np.asarray(R[lower[i]]["pat"]), 0))); r["copy_in"] = bool(ck.get("copy_in"))
        for a in range(0, len(tok), CTX):
            b = min(a + CTX, len(tok)); x = bars.inputs(r, tok, V, a, b)
            args = [torch.from_numpy(np.ascontiguousarray(v))[None] for v in x] + [torch.tensor([r[k]]) for k in ("slot", "meter", "pack", "style", "code")]
            p = torch.softmax(model(*args)[0].float(), -1).numpy()
            for u in range(a, b):
                t = r["twin"][u]
                if t >= 0 and tok[u] > 0 and tok[t] > 0 and bars.pop(np.maximum(pat[u:u + 1], 0))[0] >= 1:
                    first_copied = bool(u % 2 == 1 and r["twin"][u - 1] >= 0 and tok[u - 1] == tok[r["twin"][u - 1]])
                    out.append((r0["slot"] >= 3, float(r["alike"][u]), tok[u] == tok[t], float(p[u - a, tok[t]]), float(p[u - a, tok[u]]), u % 2, first_copied))
O = np.array(out, float); print(f"{name}: {len(O)} half-bars with a twin and at least one step, {len(R)} validation charts, the model shown the human chart so far")
for nm, m in (("Beginner-Medium", O[:, 0] == 0), ("Hard-Challenge", O[:, 0] == 1)):
    print(f"  {nm}: human charts repeat the twin's rhythm {O[m, 2].mean():.3f} of the time; the model gives it a chance of {O[m, 3].mean():.3f} (and the rhythm the human actually wrote: {O[m, 4].mean():.3f})")
    for lo, hi in ((0.5, 0.6), (0.6, 0.75), (0.75, 1.01)):
        q = m & (O[:, 1] >= lo) & (O[:, 1] < hi); print(f"      twins alike {lo:.2f}-{min(hi, 1):.2f} ({int(q.sum())}): human {O[q, 2].mean():.3f}, model {O[q, 3].mean():.3f}")
    q = m & (O[:, 5] == 1) & (O[:, 6] == 1); q0 = m & (O[:, 5] == 1) & (O[:, 6] == 0)
    print(f"      second half of a bar, when the first half repeated its twin ({int(q.sum())}): human {O[q, 2].mean():.3f}, model {O[q, 3].mean():.3f} | when it did not ({int(q0.sum())}): human {O[q0, 2].mean():.3f}, model {O[q0, 3].mean():.3f}")
