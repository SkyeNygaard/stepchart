"""Is "same music, same steps" missing in the rhythm network itself or in what the generator does around it? (Skye, 11-16:
"inconsistent behavior on similar music sections"; play_measures.py: human 57-73% of bars repeat their sound-alike bar's
rhythm exactly, our pipeline 17-49%.) On validation charts, with the network's own idea of "the earlier choice that
sounds most alike" (bars.twin_bars on what it is shown: the twin of every half bar):
  human           how often the human chart's choice is exactly its twin's
  told the answer the network shown the HUMAN chart so far: how likely it finds the twin's rhythm, where the human repeated
                  it and where the human did not (a network that had learned "repeat" would say high / low)
  on its own      the network writing the whole chart alone (plain draw, no dial, no stamina limit, no "keep the easier
                  chart's steps"): how often its choice is exactly its twin's
  python research/scratch/twin_check.py <model> [device=cpu] [charts=150]"""
import sys, pickle, numpy as np, torch
sys.path.insert(0, "src")
import bars, halfbar

name, dev, limit = sys.argv[1], torch.device(sys.argv[2] if len(sys.argv) > 2 else "cpu"), int(sys.argv[3]) if len(sys.argv) > 3 else 150
model, ck = bars.load_model(name, dev); P, V, vocab = ck["P"], len(ck["vocab"]), ck["vocab"]; C = int(ck.get("C", 3))
data = "data/bars24hx" if C == 4 or name.startswith("b10") else "data/bars24h"
rows = [r for r in pickle.load(open(f"{data}/val.pkl", "rb")) if np.mean(r["pat"] >= 0) > 0.9 and len(r["pat"]) >= 32 and not r.get("dd")]
rows = [rows[i] for i in np.random.default_rng(0).permutation(len(rows))[:limit]]
rows = [dict(r, feats=r["feats"][..., :C]) for r in rows]
if ck["extra"]: bars.link(rows, P)
tok_of = {int(k): i for i, k in enumerate(vocab)}
for r in rows:
    r["code"] = bars.style_code(r["pat"], r["slot"], ck["styles"], P); r["tok"] = np.array([tok_of.get(int(x), 0) for x in r["pat"]])
    r["twin"], r["alike"] = bars.twin_bars(r["feats"])
BANDS = ((1, 5), (6, 9), (10, 13), (14, 19)); band = lambda lv: next(i for i, (a, b) in enumerate(BANDS) if a <= lv <= b)

# told the answer: one pass over each chart with the human choices as "the choice before" and "the twin's choice"
told = [[[], []] for _ in BANDS]
with torch.no_grad():
    for r in rows:
        n = len(r["tok"]); pr = np.zeros(n); CT = bars.CTX * 2 if P == 24 else bars.CTX
        for a in range(0, n, CT):
            b = min(a + CT, n); x = bars.inputs(r, r["tok"], V, a, b)
            t = [torch.from_numpy(np.asarray(v)[None]).to(dev) for v in x] + [torch.tensor([r[k]], device=dev) for k in ("slot", "meter", "pack", "style", "code")]
            lg = model(*t)[0].float().log_softmax(-1).cpu().numpy()
            ref = np.where(r["twin"][a:b] >= 0, r["tok"][np.maximum(r["twin"][a:b], 0)], 0); pr[a:b] = np.exp(lg[np.arange(b - a), ref])
        ok = (r["twin"] >= 0) & (r["tok"] > 0) & (r["tok"][np.maximum(r["twin"], 0)] > 0); same = r["tok"] == r["tok"][np.maximum(r["twin"], 0)]
        told[band(r["meter"])][0] += pr[ok & same].tolist(); told[band(r["meter"])][1] += pr[ok & ~same].tolist()

own = bars.write_rhythms(model, ck, [dict(r, seed=[1, i]) for i, r in enumerate(rows)], dev, seed=1)
own = [np.array([tok_of.get(int(x), 0) for x in o]) for o in own]
def rate(toks):
    out = [[] for _ in BANDS]
    for r, t in zip(rows, toks):
        ok = r["twin"] >= 0
        if ok.any(): out[band(r["meter"])].append(float((t[ok] == t[np.maximum(r["twin"], 0)][ok]).mean()))
    return [np.mean(o) if o else np.nan for o in out]
h, o = rate([r["tok"] for r in rows]), rate(own)
print(f"rhythm network {name}, {len(rows)} validation charts, half bars with a twin: {100 * np.mean(np.concatenate([r['twin'] >= 0 for r in rows])):.0f}%")
print("levels: half bar's rhythm exactly its twin's - human | network on its own ;  told the answer, chance it gives the twin's rhythm where the human repeated it | where the human did not")
for i, (a, b) in enumerate(BANDS):
    print(f"  {a:2d}-{b:2d}: {100 * h[i]:3.0f}% | {100 * o[i]:3.0f}% ;  {100 * np.mean(told[i][0]) if told[i][0] else np.nan:3.0f}% | {100 * np.mean(told[i][1]) if told[i][1] else np.nan:3.0f}%")
