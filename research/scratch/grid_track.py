"""Track the validation songs with the shipped beat tracker (small0) into data/beats_small0, for the tempo-grid rule
tests (grid_rules.py). Same call as research/scratch/beats_alt.py track, over all confident-sync validation songs.
  python research/scratch/grid_track.py [device]"""
import sys, pathlib, pickle, functools, numpy as np, torch
sys.path.insert(0, "src")
from concurrent.futures import ProcessPoolExecutor
from beat_this.inference import load_model
from prep import decode
from beats import track_steps
from nets import drive


def main():
    dev = torch.device(sys.argv[1] if len(sys.argv) > 1 else "mps"); out = pathlib.Path("data/beats_small0")
    songs = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == "val" and abs(s["lag"]) <= 7 and s["lag_z"] >= 2.5]
    todo = [s for s in songs if not (out / f"{s['id']}.npz").exists()]
    model = load_model("small0", dev)
    def run(_, x):
        with torch.no_grad():
            o = model(torch.from_numpy(x["spect"]).to(dev)); return [torch.stack([o["beat"], o["downbeat"]], -1).float().cpu().numpy()]
    print(len(todo), "of", len(songs), "to track", flush=True)
    with ProcessPoolExecutor(4) as ex:
        for a in range(0, len(todo), 16):
            chunk = todo[a:a + 16]
            for s, wav in zip(chunk, ex.map(functools.partial(decode, sr=22050), [s["audio"] for s in chunk])):
                logits, b, d = drive(track_steps(wav), run); np.savez(out / f"{s['id']}.npz", logits=logits, beats=b, downbeats=d)
            print(a + len(chunk), flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
