"""Song shape and instrument-per-section: human charts vs the timing model's steps (v3, level mode, benchmark cut-offs), validation songs."""
import sys, json, pickle, pathlib, numpy as np
sys.path.insert(0, "src")
from place import onset_frames, peaks
from stems_study import onset_flags, STEMS
S = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
P = pickle.load(open(sys.argv[1], "rb")); thr = {int(k): v for k, v in json.load(open("runs/v3/bench_level.json"))["thresholds"].items()}
N = 12; shape = {}; inst = {}
for k, p in P.items():
    s = S.get(k[1])
    if k[0] != "val" or k[2] > 4 or s is None or s.get("q", 1) <= 0: continue
    ref = onset_frames(s, next(c for c in s["charts"] if c["slot"] == k[2])); est = peaks(p.astype(np.float32), thr[k[2]])[0]
    if len(ref) < 40 or len(est) < 40: continue
    g = "Beginner-Medium" if k[2] < 3 else "Hard-Challenge"
    edges = np.linspace(ref[0], ref[-1] + 1, N + 1)
    h = np.histogram(ref, edges)[0] / len(ref); m = np.histogram(est, edges)[0]; inside = m.sum(); m = m / max(inside, 1)
    mel = np.load(f"data/feat/{k[1]}.npy", mmap_mode="r"); loud = np.array([np.asarray(mel[int(a):int(b)], np.float32).mean() for a, b in zip(edges[:-1], edges[1:])])
    cc = lambda a, b: float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else np.nan
    shape.setdefault(g, []).append([cc(h, m), cc(h, loud), cc(m, loud), h[0] * N, m[0] * N, h.max() * N, m.max() * N, h[-1] * N, m[-1] * N,
                                    h[N // 2:].sum(), m[N // 2:].sum(), int(h.argmax()) == int(m.argmax()), 1 - inside / len(est), h.std() * N, m.std() * N])
    f = pathlib.Path(f"data/hear/stems/{k[1]}.npy")
    if not f.exists(): continue
    fl = onset_flags(np.load(f))
    for a in range(int(ref[0]), int(ref[-1]), 1000):
        r = ref[(ref >= a) & (ref < a + 1000)]; e = est[(est >= a) & (est < a + 1000)]
        if len(r) < 6 or len(e) < 6: continue
        sh, se = fl[np.clip(r, 0, len(fl) - 1)].mean(0), fl[np.clip(e, 0, len(fl) - 1)].mean(0)
        inst.setdefault(g, []).append((int(sh.argmax()), int(se.argmax()), sh.max(), se.max(), np.sort(sh)[-1] - np.sort(sh)[-2], np.sort(se)[-1] - np.sort(se)[-2]))
print("SONG SHAPE: each chart's steps spread over 12 equal parts of the chart (1.0 = an average part)")
for g, rows in shape.items():
    m = np.nanmean(np.array(rows, float), 0)
    print(f"{g} ({len(rows)} charts)")
    print(f"  how closely our spread follows the human's (1 = identical shape): {m[0]:.2f};  our densest part is the human's densest part in {m[11]:.0%} of charts")
    print(f"  follows the music's loudness:        human {m[1]:.2f}   ours {m[2]:.2f}")
    print(f"  opening part / busiest / closing:    human {m[3]:.2f} / {m[5]:.2f} / {m[7]:.2f}   ours {m[4]:.2f} / {m[6]:.2f} / {m[8]:.2f}")
    print(f"  share of steps in the second half:   human {m[9]:.1%}   ours {m[10]:.1%};  unevenness (spread of the 12 parts): human {m[13]:.2f}  ours {m[14]:.2f};  our steps outside the human chart's span: {m[12]:.1%}")
print("\nINSTRUMENT PER SECTION: in each 10-second stretch, the instrument most of the steps land on")
for g, rows in inst.items():
    a = np.array(rows, float); hs, es = a[:, 0].astype(int), a[:, 1].astype(int)
    print(f"{g} ({len(a)} stretches)")
    print("  most-followed instrument, human: " + "  ".join(f"{STEMS[i]} {np.mean(hs == i):.0%}" for i in range(4)) + "   ours: " + "  ".join(f"{STEMS[i]} {np.mean(es == i):.0%}" for i in range(4)))
    print(f"  ours follows the same instrument as the human in {np.mean(hs == es):.0%} of stretches;  where the human follows something other than drums ({np.mean(hs != 0):.0%} of stretches): {np.mean(es[hs != 0] == hs[hs != 0]):.0%}")
    print(f"  share of steps on that instrument: human {a[:, 2].mean():.0%}  ours {a[:, 3].mean():.0%};  lead over the runner-up: human {a[:, 4].mean():.0%}  ours {a[:, 5].mean():.0%}")
