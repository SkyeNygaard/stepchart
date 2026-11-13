"""Two reference points for step timing, scored exactly like our model (same songs, same matching rule):
  flux - no learning at all: "step wherever the music suddenly gets louder" (spectral flux peaks)
  ddc  - the published Dance Dance Convolution timing model (2017), pretrained weights from the ddc_onset package
For both, the threshold per difficulty and one global timing shift are tuned on validation songs, then frozen for test.
Usage: python src/baselines.py flux|ddc"""
import json, pathlib, pickle, subprocess, sys
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from place import index, usable, onset_frames, peaks, prf, STYLES, ROOT
from chart import onset_strength as flux


def curve_flux(s):
    f = flux(np.load(ROOT / "feat" / f"{s['id']}.npy", mmap_mode="r"))
    f = f / (np.percentile(f, 99) + 1e-6)
    return {slot: f for slot in range(6)}


def curve_ddc(s):
    import torch
    torch.set_num_threads(1)
    from ddc_onset import compute_onset_salience, Difficulty
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", s["audio"], "-ac", "1", "-ar", "44100", "-f", "f32le", "-"], capture_output=True).stdout
    wav = np.frombuffer(raw, dtype=np.float32).copy()
    out = {}
    for slot in {c["slot"] for c in s["charts"]}:
        out[slot] = compute_onset_salience(wav, 44100, difficulty=Difficulty(min(slot, 4)))
    return out


def run(kind, split):
    songs = [s for s in index() if s["split"] == split and usable(s)]
    with Pool(3) as pool:
        curves = pool.map(curve_flux if kind == "flux" else curve_ddc, songs, chunksize=2)
    return [(s, c, cv[c["slot"]]) for s, cv in zip(songs, curves) for c in s["charts"]]


if __name__ == "__main__":
    kind = sys.argv[1]
    val, test = run(kind, "val"), run(kind, "test")
    grid = np.arange(0.02, 0.9, 0.02)
    best = (-1, 0)
    for sh in range(-3, 4):          # one global timing shift for the method, in 10 ms frames
        f = np.mean([prf(onset_frames(s, c), peaks(p, 0.2 if kind == "ddc" else 0.3)[0] + sh)[2] for s, c, p in val])
        best = max(best, (f, sh))
    sh = best[1]
    thr = {}
    for slot in range(6):
        sub = [(s, c, p) for s, c, p in val if c["slot"] == slot]
        thr[slot] = float(grid[int(np.argmax([np.mean([prf(onset_frames(s, c), peaks(p, t)[0] + sh)[2] for s, c, p in sub]) for t in grid]))]) if sub else 0.3
    res = []
    for s, c, p in test:
        ref = onset_frames(s, c); est = peaks(p, thr[c["slot"]])[0] + sh
        pr = prf(ref, est)
        res.append({"id": s["id"], "style": s["style"], "slot": c["slot"], "n": len(ref), "p": pr[0], "r": pr[1], "f20": pr[2],
                    "f50": prf(ref, est, 5)[2], "f20_topn": prf(ref, peaks(p, count=len(ref))[0] + sh)[2]})
    pathlib.Path("runs/baselines").mkdir(parents=True, exist_ok=True)
    json.dump({"thresholds": thr, "shift_frames": sh, "charts": res}, open(f"runs/baselines/{kind}_test.json", "w"))
    from packs import POP_PACKS
    bench = set(json.load(open("data/benchmark_test_ids.json")))
    pop = {s["id"] for s in index() if s["pack"] in POP_PACKS}
    names = ["Beginner", "Easy", "Medium", "Hard", "Challenge"]
    mean = lambda rs, k: np.mean([r[k] for r in rs]) if rs else float("nan")
    for title, ids in (("BENCHMARK (172 frozen test songs)", bench), ("POP test songs", pop)):
        rs = [r for r in res if r["id"] in ids]
        print(f"\n{kind} on {title}: {len(rs)} charts from {len({r['id'] for r in rs})} songs")
        print(f"{'':10s} {'charts':>6s} {'prec':>6s} {'recall':>6s} {'F1@20ms':>8s} {'F1@50ms':>8s}")
        for g, sub in [("ALL", rs)] + [(names[k], [r for r in rs if r["slot"] == k]) for k in range(5)]:
            print(f"{g:10s} {len(sub):6d} {mean(sub, 'p'):6.3f} {mean(sub, 'r'):6.3f} {mean(sub, 'f20'):8.3f} {mean(sub, 'f50'):8.3f}")
