"""Save a timing model's raw output (step probability for every 10 ms) for every validation and test chart, so decision
rules can be tried offline without re-running the model.
  python src/cache_probs.py <model name> [typical|told]   ->  runs/<model>/probs_<mode>.pkl  {(split, song id, slot): float16 array}"""
import pathlib, pickle, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np, torch
from place import index, usable, song_inputs, predict, typical_nps, load_model, STYLES

if __name__ == "__main__":
    name, mode = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "typical"
    dev = torch.device("mps")
    model, _ = load_model(name, dev)
    typ = typical_nps()
    out = {}
    for s in (s for s in index() if s["split"] in ("val", "test") and usable(s)):
        mel, beat = song_inputs(s)
        for c in s["charts"]:
            nps = typ.get((s["style"], c["slot"]), c["nps"]) if mode == "typical" else c["nps"]
            out[(s["split"], s["id"], c["slot"])] = predict(model, mel, beat, c["slot"], STYLES[s["style"]], nps, dev).astype(np.float16)
    pickle.dump(out, open(f"runs/{name}/probs_{mode}.pkl", "wb"))
    print(name, mode, len(out), "charts cached")
