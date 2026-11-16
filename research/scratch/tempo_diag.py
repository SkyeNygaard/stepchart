"""Are 'wandering' songs steady in sections? A steady tempo fitted to each 24 s window of tracked beats."""
import sys, json, glob, torch, numpy as np
sys.path.insert(0, "src")
import generate as G
from prep import decode, logmel
from beats import track_steps
from nets import drive, torch_runner
from chart import tempo_map, comb_fit, onset_strength, GRID_SHIFT
meta = json.load(open("runs/meta.json")); dev = torch.device("mps")
run = torch_runner(dev, G.load_placer(meta["placer"], dev)[0], G.load_arrows(meta["arrows"], dev))
out = {}
for pat in sys.argv[1:]:
    path = glob.glob(pat, recursive=True)[0]; logits, beats, downs = drive(track_steps(decode(path, 22050)), run)
    beats = np.asarray(beats, float) + GRID_SHIFT; out[path] = dict(beats=beats.tolist(), downs=np.asarray(downs, float).tolist())
    grid, info = tempo_map(beats - GRID_SHIFT, downs, onset=onset_strength(logmel(decode(path))))
    d = np.diff(beats); med = np.median(d)
    print(f"{path.split('/')[-1][:36]:36s} {len(beats)} beats over {beats[-1]:.0f} s; verdict {'steady' if info['steady'] else 'WANDERS'}, {info['bpm']} BPM, beats on one steady grid {info['on_grid_share']:.0%}; beat gaps: typical {med * 1000:.0f} ms, {np.mean(np.abs(d - med) > 0.15 * med):.0%} of gaps off by 15%+")
    rows = []
    for a in np.arange(beats[0], beats[-1] - 12, 12.0):
        b = beats[(beats >= a) & (beats < a + 24)]
        if len(b) < 12: continue
        cands = med * np.linspace(0.94, 1.06, 2401); sc = np.array([comb_fit(b, p)[0] for p in cands]); p = cands[sc.argmax()]; _, tl = comb_fit(b, p)
        on = np.mean(np.abs((b - tl + p / 2) % p - p / 2) < 0.035); rows.append((a, 60 / p, on))
    print("   window start (s): " + " ".join(f"{r[0]:5.0f}" for r in rows))
    print("   local tempo:      " + " ".join(f"{r[1]:5.1f}" for r in rows))
    print("   beats on it (%):  " + " ".join(f"{100 * r[2]:5.0f}" for r in rows))
json.dump(out, open("/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad/beats_cache.json", "w"))
