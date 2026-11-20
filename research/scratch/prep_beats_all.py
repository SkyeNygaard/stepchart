"""11-20 (NOTEBOOK "f13"): the beat finder (small0) over every song of the writer's training data that has no output yet
-> data/beats_small0/<id>.npz (logits [frames at 50 a second, 2] float16, beats, downbeats: as src/beats.py writes them).
On the processor only, one thread a worker, so a training run on the GPU is left alone.
  python research/scratch/prep_beats_all.py [workers=6]"""
import sys, pickle, pathlib, time, numpy as np
from multiprocessing import Pool
sys.path[:0] = ["src", "research/scratch"]
OUT = pathlib.Path("data/beats_small0"); G = {}


def one(job):
    sid, audio = job
    try:
        import torch
        if "run" not in G:
            torch.set_num_threads(1)
            from nets import torch_runner
            G["run"] = torch_runner(torch.device("cpu"), beats="small0")
        from prep import decode
        from beats import track_steps
        from nets import drive
        logits, beats, downs = drive(track_steps(decode(audio, 22050)), G["run"])
        np.savez(OUT / f"{sid}.npz", logits=logits.astype(np.float16), beats=beats, downbeats=downs); return sid, None
    except Exception as e:
        return sid, repr(e)[:200]


if __name__ == "__main__":
    index = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
    need = sorted({r["song"] for s in ("val", "valx", "train", "extra") for r in pickle.load(open(f"data/bars48w/{s}.pkl", "rb"))})
    todo = [(i, index[i]["audio"]) for i in need if not (OUT / f"{i}.npz").exists()]; print(len(todo), "songs to do", flush=True); t0 = time.time()
    with Pool(int(next((a.split("=")[1] for a in sys.argv[1:] if a.startswith("workers=")), 6))) as pool:
        for k, (sid, err) in enumerate(pool.imap_unordered(one, todo, chunksize=4)):
            if err: print("FAILED", sid, err, flush=True)
            if k % 200 == 0: print(f"{k} of {len(todo)} after {(time.time() - t0) / 60:.1f} min", flush=True)
    print("done", flush=True)
