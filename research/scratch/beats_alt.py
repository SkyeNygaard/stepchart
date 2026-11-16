"""Another beat tracker through our own tempo-grid check. Step 1 runs it over held-out songs and keeps its beats; step 2
compares the grids the generator would build from them with the human charts' own beat lines, next to the tracker in
use (data/beats).
  python beats_alt.py track <checkpoint: small0 | final0 | path.ckpt> <out dir> [device]     test and validation songs
  python beats_alt.py check <dir> [dir ...]                                                  (data/beats is always shown)"""
import sys, json, pathlib, pickle, functools, numpy as np
sys.path.insert(0, "src")
ALL = [s for s in pickle.load(open("data/index.pkl", "rb")) if abs(s["lag"]) <= 7 and s["lag_z"] >= 2.5]
HELD = [s for s in ALL if s["split"] in ("test", "val") and pathlib.Path(f"data/beats/{s['id']}.npz").exists() and pathlib.Path(f"data/feat/{s['id']}.npy").exists()]
def main():
    if sys.argv[1] == "track":
        import torch, time
        from concurrent.futures import ProcessPoolExecutor
        from beat_this.inference import load_model
        from prep import decode
        from beats import track_steps
        from nets import drive
        name, out = sys.argv[2], pathlib.Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True); dev = torch.device(sys.argv[4] if len(sys.argv) > 4 else "mps")
        model = load_model(name, dev)
        def run(_, x):
            with torch.no_grad():
                o = model(torch.from_numpy(x["spect"]).to(dev)); return [torch.stack([o["beat"], o["downbeat"]], -1).float().cpu().numpy()]
        todo = [s for s in HELD if not (out / f"{s['id']}.npz").exists()]; t_net = 0.0; secs = 0.0
        with ProcessPoolExecutor(6) as ex:
            for a in range(0, len(todo), 24):
                chunk = todo[a:a + 24]
                for s, wav in zip(chunk, ex.map(functools.partial(decode, sr=22050), [s["audio"] for s in chunk])):
                    t0 = time.perf_counter(); logits, b, d = drive(track_steps(wav), run); t_net += time.perf_counter() - t0; secs += len(wav) / 22050
                    np.savez(out / f"{s['id']}.npz", logits=logits, beats=b, downbeats=d)
                print(a + len(chunk), "of", len(todo), flush=True)
        print(f"{len(todo)} songs tracked with {name}: {t_net:.0f} s for {secs / 60:.0f} minutes of music ({1000 * t_net / max(secs, 1) * 60:.0f} ms per minute of music) on {dev}")
    else:
        from chart import tempo_map, onset_strength, GRID_SHIFT, DOUBLE_BELOW
        from packs import POP_PACKS
        bench = set(json.load(open("data/benchmark_test_ids.json")))
        def stats(songs, d):
            rows = []
            for s in songs:
                c = s["charts"][0]
                if c["n_bpm_changes"] or c["n_stops"] or not pathlib.Path(f"{d}/{s['id']}.npz").exists(): continue
                b = np.load(f"{d}/{s['id']}.npz")
                if len(b["beats"]) < 16: rows.append((999.0, 0.0, -1, 99.0, 0.0)); continue
                g, info = tempo_map(b["beats"], b["downbeats"], shift=GRID_SHIFT, double_below=DOUBLE_BELOW, onset=onset_strength(np.load(f"data/feat/{s['id']}.npy", mmap_mode="r")))
                p_h, t0 = np.polyfit(c["beat"].astype(float), c["t"].astype(float) + s["lag"] / 100, 1); n = np.arange(int(np.ceil((5 - t0) / p_h)), int((s["seconds"] - 5 - t0) / p_h)); mine = g.beat_at(t0 + n * p_h)
                rows.append((float(np.median(mine - np.round(mine))) * 60 / info["bpm"] * 1000, 60 / p_h / info["bpm"], int(np.bincount((np.round(mine).astype(int) - n) % 4, minlength=4).argmax()), float(np.abs(mine - mine[0] - (n - n[0])).max()), float(info["steady"])))
            r = np.array(rows, float); same = np.abs(r[:, 1] - 1) < 0.02; off = np.abs(r[:, 0]); bars = r[:, 2] == 0; good = same & (off < 20) & (r[:, 3] < 0.25)
            return f"{len(r):4d} songs | same tempo {same.mean():.1%} | double or half {np.mean((np.abs(r[:, 1] - 2) < 0.04) | (np.abs(r[:, 1] - 0.5) < 0.01)):.1%} | within 10 ms {np.mean(off[same] < 10):.1%} | bar start right {bars[same].mean():.1%} | everything right {np.mean(good & bars):.1%} | judged steady {r[:, 4].mean():.1%}"
        groups = {"benchmark test songs": [s for s in HELD if s["split"] == "test" and s["id"] in bench], "pop test songs": [s for s in HELD if s["split"] == "test" and s["pack"] in POP_PACKS],
                  "all test songs": [s for s in HELD if s["split"] == "test"], "all validation songs": [s for s in HELD if s["split"] == "val"]}
        for nm, songs in groups.items():
            print(nm)
            for d in ["data/beats"] + sys.argv[2:]: print(f"   {d.split('/')[-1]:14s} {stats(songs, d)}", flush=True)

if __name__ == "__main__":     # (decoding runs in other processes, which load this file again)
    main()
