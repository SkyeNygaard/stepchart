"""Rhythm networks told more, so that less has to be patched afterwards (NOTEBOOK 11-16 evening). b5's recipe on the rebuilt
inputs (data/bars24hx), plus one or both of:
  aim     ONE more input, the same for every half bar of a chart, so that no dial has to pick among drafts afterwards
          (the dial keeps drafts asked 3 levels up on full songs, whose streams sit at the ceiling):
            peak   log of the chart's busiest 8 seconds, in steps a second (what a level feels like at its hardest)
            mean   log of the chart's steps a second, first step to last (the dial's own target, learned instead of picked)
            none   no such input
          The stock file gets the typical value per level ("aim": 19 numbers, the median over the official arcade
          training charts of that level), which generate.bar_rhythms then asks for.
  sound   "the earlier half bar most alike" comes from the sound (bars.sound_twins) instead of from the timing model's
          opinion (bars.twin_bars): human charts repeat the bar that sounds alike (twin_pointer.py). The stock file says
          so ("pointer"), and generate.bar_rhythms points the same way.
  python research/scratch/train_aim.py <name> <peak|mean|none> [sound] [c3] [no-dd] [steps]"""
import sys, argparse, pickle, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
import bars, halfbar                                            # halfbar: a half-bar stock's describe / view
from twin_pointer import edges_of

name, aim = sys.argv[1], sys.argv[2]; steps = next((int(a) for a in sys.argv[3:] if a.isdigit()), 6000); sound = "sound" in sys.argv
bars.DATA, bars.CTX = __import__("os").environ.get("DATA", "data/bars24hx"), 128      # DATA=<folder>: other prepared inputs
index = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
TABLE = np.zeros(19, np.float32)

def aim_of(t, kind):
    t = np.unique(np.round(np.asarray(t, float), 3))
    return float(np.log((np.searchsorted(t, t + 8.0) - np.arange(len(t))).max() / 8.0)) if kind == "peak" else float(np.log(len(t) / max(t[-1] - t[0], 8.0)))

def chart_of(r):
    cs = [c for c in index[r["song"]]["charts"] if c["slot"] == r["slot"] and c["is_step"].sum() >= 16 and not c["n_stops"]]
    return next((c for c in cs if c.get("level", c["meter"]) == r["meter"]), cs[0])

def more(tr, va, P):
    from place import STYLES
    cache = pathlib.Path(bars.DATA) / "sound_twins.pkl"; kept = pickle.load(open(cache, "rb")) if sound and cache.exists() else {}; new = 0; mel = (None, None)
    for r in tr + va:
        c = chart_of(r)
        if aim != "none":
            r["aim"] = aim_of(np.asarray(c["t"])[c["is_step"]], aim)
            r["below"] = np.concatenate([r["below"], np.full((len(r["below"]), 1), r["aim"], np.float32)], 1)
        if sound:                                               # (a drums-down copy is pointed by the song as it is: the same bars repeat)
            key = (r["song"], r["slot"], int(r["meter"]), int(r["b0"]), len(r["pat"]))
            if key not in kept:
                if mel[0] != r["song"]: mel = (r["song"], np.load(f"data/feat/{r['song']}.npy", mmap_mode="r"))
                kept[key] = bars.sound_twins(mel[1], edges_of(index[r["song"]], c, r["b0"], len(r["pat"])), r["b0"]); new += 1
            r["twin"], r["alike"] = kept[key]
    if new: pickle.dump(kept, open(cache, "wb"))
    if sound: print(f"pointed by sound: {len(kept)} charts ({new} worked out now)", flush=True)
    if aim != "none":
        by = {}
        for r in tr:                                            # the typical value per level: official arcade charts (the style we write in)
            if not r.get("dd") and r["style"] == STYLES["ddr_ac"]: by.setdefault(int(r["meter"]), []).append(r["aim"])
        lv = sorted(k for k in by if 1 <= k <= 19 and len(by[k]) >= 5)
        TABLE[:] = np.maximum.accumulate(np.interp(np.arange(1, 20), lv, [np.median(by[k]) for k in lv]))      # (never falling from one level to the next)
        print(f"aim ({aim}), typical per level 1-19, as steps a second: " + " ".join(f"{np.exp(x):.2f}" for x in TABLE), flush=True)

if __name__ == "__main__":
    assert aim_of(np.arange(0, 60, 0.25), "peak") == float(np.log(4.0)) and abs(aim_of(np.arange(0, 60, 0.25), "mean") - np.log(240 / 59.75)) < 1e-9
    bars.train(argparse.Namespace(name=name, grid=24, styles_from="b1", link=True, steps=steps, batch=64, lr=5e-4, device=__import__("os").environ.get("DEV", "mps"), train_on="train",
                                  no_dd="no-dd" in sys.argv, channels=3 if "c3" in sys.argv else None, more=more))
    stock = dict(np.load(f"runs/{name}/stock.npz"))
    np.savez(f"runs/{name}/stock.npz", **stock, **({"aim": TABLE, "aim_kind": aim} if aim != "none" else {}), **({"pointer": "sound"} if sound else {}))
    print("stock written: " + ", ".join(k for k in ("aim", "pointer") if k in np.load(f"runs/{name}/stock.npz")), flush=True)
