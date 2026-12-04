"""Does a writer chart loud noise as music? (NOTEBOOK 12-04, "Phones, resending ratings, and how Flow treats noise"; f15.)
The made-up files of that test, rebuilt here with the same random sequence and formulas (the page made them in
JavaScript): 30 s of a drum beat at 120 BPM, of a slowly swelling rumbling hiss (pink noise), of plain hiss (white
noise); and "break": 30 s of the beat, 20 s of the rumbling hiss at the beat's loudness, 30 s of the beat. Each writer
named writes every file with the local generator (seeds 0-2), and the steps are counted per level in each part.
  python research/scratch/noise_test.py f14 f15        (runs/meta_<name>.json each)"""
import sys, json, pathlib, shutil, numpy as np, soundfile as sf, torch
sys.path[:0] = ["src", "research/scratch"]
from generate import make, load_arrows
from preview import chart_json

SR, N = 44100, 44100 * 30


def sounds():
    seed = [7.0]
    def rnd():                                                     # the page's generator, in the same double-precision sums
        seed[0] = (seed[0] * 1103515245.0 + 12345.0) % 2147483648.0; return seed[0] / 2147483648.0 * 2 - 1
    white = np.array([rnd() * 0.3 for _ in range(N)], np.float32)
    pink = np.zeros(N, np.float32); b0 = b1 = b2 = 0.0
    for i in range(N):
        w = rnd(); b0 = 0.99765 * b0 + w * 0.099; b1 = 0.963 * b1 + w * 0.2965; b2 = 0.57 * b2 + w * 1.0527
        pink[i] = (b0 + b1 + b2 + w * 0.1848) * 0.08 * (0.6 + 0.4 * np.sin(i / SR * 0.7))
    r = np.array([rnd() for _ in range(2 * N)]); r1, r2 = r[0::2], r[1::2]; t = np.arange(N) / SR
    beat, half, bar, off = t % 0.5, (t + 0.25) % 0.5, t % 2, (t + 0.5) % 1
    drum = (0.6 * np.sin(2 * np.pi * (50 + 80 * np.exp(-beat * 30)) * beat) * np.exp(-beat * 12) * ((bar < 0.5) | ((bar >= 1) & (bar < 1.5)))
            + 0.25 * r1 * np.exp(-off * 25) * (off < 0.2) + 0.08 * r2 * np.exp(-half * 40) + 0.15 * np.sin(2 * np.pi * 110 * t) * np.exp(-beat * 4)).astype(np.float32)
    rms = lambda a: float(np.sqrt(np.mean(np.square(a.astype(np.float64)))))
    brk = np.concatenate([drum, pink[:SR * 20] * (rms(drum) / rms(pink)), drum])
    return {"drum": drum, "pink hiss": pink, "white hiss": white, "break": brk}


if __name__ == "__main__":
    tmp = pathlib.Path("runs/noise_test"); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
    for k, x in sounds().items():                                  # 16-bit, as the page wrote them
        sf.write(tmp / f"{k}.wav", np.trunc(np.clip(x, -1, 1) * 32767).astype(np.int16), SR, subtype="PCM_16")
    dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu"); LV = (5, 9, 13, 17)
    for n in sys.argv[1:]:
        meta = json.load(open(f"runs/meta_{n}.json")); arrow = load_arrows(meta["arrows"], dev); res = {}
        for k in ("drum", "pink hiss", "white hiss", "break"):
            for seed in (0, 1, 2):
                info = make(tmp / f"{k}.wav", title=f"noise test {k}", out=str(tmp / n), seed=seed, meta=meta, arrow=arrow, dev=dev)
                cs = chart_json(next(pathlib.Path(info["folder"]).glob("*.sm")))["charts"]
                for lv in LV:
                    c = min(cs, key=lambda c: abs(c["meter"] - lv)); t = np.unique([x[0] for x in c["notes"]])
                    parts = {"all": len(t)} if k != "break" else {"hiss": int(((t >= 30) & (t < 50)).sum()), "hiss first 5 s": int(((t >= 30) & (t < 35)).sum()), "beat": int(((t < 30) | (t >= 50)).sum())}
                    for p, v in parts.items(): res.setdefault((k, p, lv), []).append(v)
                shutil.rmtree(info["folder"], ignore_errors=True)
        print(f"{n}: steps, mean of 3 seeds, at levels {' / '.join(map(str, LV))}")
        for (k, p) in dict.fromkeys((k, p) for k, p, _ in res):
            print(f"  {k + ', ' + p if p != 'all' else k:28s} " + " / ".join(f"{np.mean(res[(k, p, lv)]):5.1f}" for lv in LV))
        json.dump({f"{k}|{p}|{lv}": v for (k, p, lv), v in res.items()}, open(f"runs/noise_test_{n}.json", "w"))
    shutil.rmtree(tmp, ignore_errors=True)
