"""What should a chart's number be, and which numbers should a song offer? (Skye, 11-16: "inconsistent difficulty, weirdness in
which difficulties are available".) Today a chart is numbered by its steps a second over the song's music time, never above
the level asked, and dropped if it repeats a number. Here: a difficulty estimator that does not care how long the song is -
trees on (busiest 8 s, busiest 30 s, longest run of steps under 0.17 s apart, share of 16th notes), trained on the official
arcade training charts - numbers every chart as written for each level asked, and a song offers each number once.
Full songs through the analysis as the site runs it (no separated parts), settings changed by key=value (as endtoend.py).
  python research/scratch/label_check.py <device> <rhythm model> [key=value ...] -- <audio> [<audio> ...]"""
import sys, json, pickle, numpy as np, torch
sys.path.insert(0, "src")
from prep import decode, logmel
from nets import drive
from place import usable
from sklearn.ensemble import HistGradientBoostingRegressor
import generate, bars

def feats(t, six):
    """t: step times (one per row), six: is the row on a 16th. -> [busiest 8 s, busiest 30 s (both steps a second), longest fast run, 16ths]"""
    o = np.argsort(t); t, six = np.asarray(t, float)[o], np.asarray(six, bool)[o]; span = max(t[-1] - t[0], 1.0)
    most = lambda w: (np.searchsorted(t, t + w) - np.arange(len(t))).max() / min(w, span); run = best = 0
    for f in np.diff(t) < 0.17: run = run + 1 if f else 0; best = max(best, run)
    return [most(8.0), most(30.0), best + 1, six.mean()]

def human(split):
    X, y = [], []
    for s in pickle.load(open("data/index.pkl", "rb")):
        if s["split"] != split or not usable(s) or s["style"] != "ddr_ac": continue
        for c in s["charts"]:
            st = c["is_step"]
            if c["slot"] > 4 or st.sum() < 16: continue
            b = np.asarray(c["beat"])[st] * 4; X.append(feats(np.asarray(c["t"])[st], (np.abs(b - np.round(b)) < 0.01) & (np.round(b) % 2 == 1))); y.append(c.get("level", c["meter"]))
    return np.array(X), np.array(y)

if __name__ == "__main__":
    k = sys.argv.index("--"); dev, model, sets, songs = torch.device(sys.argv[1]), sys.argv[2], sys.argv[3:k], sys.argv[k + 1:]
    meta = dict(json.load(open("runs/meta.json")), bars=model, vocal_led=False)
    for kv in sets:
        key, v = kv.split("=", 1)
        try: meta[key] = json.loads(v)
        except ValueError: meta[key] = v
    Xte, yte = human("test"); Xte, yte = Xte[yte >= 1], yte[yte >= 1]      # (level 0 = no modern level known: not an answer)
    W9 = np.array(json.load(open("runs/feel.json"))["w"]); G = lambda X: (lambda F: np.c_[F, F ** 2, np.ones(len(F))])(np.c_[np.log(np.asarray(X, float)[:, :3]), np.asarray(X, float)[:, 3]]) @ W9
    class est: predict = staticmethod(G)                         # the formula the generator itself uses (generate.feel_level, fit_feel.py)
    err = np.abs(est.predict(Xte) - yte)
    print(f"estimator: the felt-level formula; on {len(yte)} human arcade test charts it misses the human number by typically {np.median(err):.2f} levels (90% within {np.percentile(err, 90):.2f})")
    WROTE = []; _br = generate.bar_rhythms
    def bar_rhythms(*a, **kw):                                   # every level's steps as written, before the relabelling in timing_steps
        out, code = yield from _br(*a, **kw); WROTE[:] = [(lv, tk) for _, lv, tk, _ in out]; return out, code
    generate.bar_rhythms = bar_rhythms
    placer = generate.load_placer(meta["placer"], dev)[0]; arrow = generate.load_arrows(meta["arrows"], dev); run = generate.fast_runner(meta, dev, placer, arrow)
    rows, sets_new, sets_old, point = [], [], [], []; TOLS = (0.5, 0.75, 1.0); sets_tol = {x: [] for x in TOLS}
    for audio in songs:
        mel, wav22 = logmel(decode(audio)), decode(audio, 22050)
        song = drive(generate.timing_steps(mel, wav22, audio.split("/")[-1][:24], "", "x.ogg", meta), run); g = song["grid"]
        bpm = 60.0 / float(np.median(np.diff(g.time_at(np.arange(8.0, 200.0)))))
        lo, hi = min(int(tk.min()) // 96 for _, tk in WROTE), max(int(tk.max()) // 96 for _, tk in WROTE)      # half bars (96 ticks each)
        tw, al = bars.sound_twins(mel, g.time_at(2.0 * np.arange(lo, hi + 2)), lo)
        new, last = [], 0
        for lv, tk in sorted(WROTE, key=lambda x: x[0]):
            if len(tk) < 16: continue
            pat = {}
            for u, q in zip(tk // 96 - lo, tk % 96): pat.setdefault(int(u), set()).add(int(q))
            us = [u for u in range(min(pat), max(pat) + 1) if tw[u] >= 0]       # inside the chart, as twin_pointer.py counts human charts
            point.append((lv, np.mean([pat.get(u, set()) == pat.get(int(tw[u]), set()) for u in us]), np.mean([pat.get(u, set()) == pat.get(int(tw[u]), set()) for u in us if al[u] >= np.quantile(al[tw >= 0], 0.42)])))
            f = feats(g.time_at(tk / generate.TICKS), np.isin(tk % 48, (12, 36))); e = float(est.predict([f])[0]); rows.append([lv, e, bpm] + f)
            if int(round(e)) > last: last = int(round(e)); new.append(last)
        sets_new.append(new); sets_old.append(sorted(c["level"] for c in song["todo"]))
        for tol in TOLS:                                         # the level asked stands when the felt level is this close to it (generate "feel_tol")
            got, last = [], 0
            for lv, e in sorted((r[0], r[1]) for r in rows[-len([w for w in WROTE if len(w[1]) >= 16]):]):
                real = int(lv) if abs(e - lv) <= tol else int(np.clip(round(e), 1, 19))
                if real > last: last = real; got.append(real)
            sets_tol[tol].append(got)
        print(f"{audio.split('/')[-1][:28]:28s} {len(mel) / 6000:.1f} min {bpm:5.1f} BPM | offered now: {' '.join(map(str, sets_old[-1]))} | by the estimator: {' '.join(map(str, new))}", flush=True)
    R = np.array(rows); cell = lambda a: f"{np.median(a):5.1f} ({np.percentile(a, 10):5.1f}-{np.percentile(a, 90):5.1f})"
    print(f"\n{model} {' '.join(sets)}: charts as written for the level asked - the estimator's number ; busiest 8 s (steps) ; longest fast run - typical (10-90%); human arcade test charts of that number alongside")
    for lv in range(1, 20):
        k = R[:, 0] == lv; h = Xte[yte == lv]
        if k.sum() >= 2:
            print(f"  asked {lv:2d}: {cell(R[k, 1])} ; {cell(R[k, 3] * 8)} | {cell(h[:, 0] * 8) if len(h) > 2 else '-':>19} ; {cell(R[k, 5])} | {cell(h[:, 2]) if len(h) > 2 else '-':>19}")
    slow = R[:, 2] < 115
    print("asked 13, the estimator's number: songs under 115 BPM " + (cell(R[(R[:, 0] == 13) & slow, 1]) if ((R[:, 0] == 13) & slow).sum() > 1 else "-") + " ; faster songs " + (cell(R[(R[:, 0] == 13) & ~slow, 1]) if ((R[:, 0] == 13) & ~slow).sum() > 1 else "-"))
    for name, S in (("offered now", sets_old), ("by the estimator", sets_new), *((f"if the level asked stands within {x} of the felt level", sets_tol[x]) for x in TOLS)):
        n = np.array([len(s) for s in S]); gaps = [max(np.diff(s)) if len(s) > 1 else 0 for s in S]
        if name.startswith("if the level asked stands within 0.75"): print("  per song: " + " | ".join(" ".join(map(str, s)) for s in S))
        print(f"levels {name}: per song typically {np.median(n):.0f} ({n.min()}-{n.max()}); hardest typically {np.median([s[-1] for s in S]):.0f} ({min(s[-1] for s in S)}-{max(s[-1] for s in S)}); largest jump between neighbours typically {np.median(gaps):.0f} (up to {max(gaps)})")
    Pt = np.array(point)
    print("a half bar's rhythm is exactly that of the half bar the SOUND points at (twin_pointer.py; human validation cuts 72 / 54 / 54 / 51% over all half bars, 78 / 66 / 65 / 60% over the most-alike 58%), levels asked 1-5 / 6-9 / 10-13 / 14+: "
          + " / ".join(f"{100 * Pt[(Pt[:, 0] >= a) & (Pt[:, 0] <= b), 1].mean():.0f}%" for a, b in ((1, 5), (6, 9), (10, 13), (14, 19))) + " ; most-alike 58%: "
          + " / ".join(f"{100 * Pt[(Pt[:, 0] >= a) & (Pt[:, 0] <= b), 2].mean():.0f}%" for a, b in ((1, 5), (6, 9), (10, 13), (14, 19))))
