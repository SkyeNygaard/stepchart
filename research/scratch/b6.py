"""Two one-change variants of the half-bar rhythm model b5, each a 13-minute training run scored the same way as b5
(validation: how many equally likely rhythms it narrows a half bar down to; b5: 2.82).
  python b6.py stems   b6: also told, per position, how sharply each separated instrument (drums, bass, other, vocals)
                       starts a sound - where the song has been separated (742 of 3,874 training songs, all validation songs)
  python b6.py own     b7: half the time shown the easier chart the MODEL wrote, not the human's (it only ever sees its own
                       when generating) - for the training charts the critic's data step wrote (data/critic/train_fake.pkl)
  python b6.py sub / subplain   the clean test of the instrument features: trained on the separated songs only, with / without them
  python b6.py ahead   b8: also shown the timing model's opinion and the loudness curve for the four half bars after the next (b5 sees two)
  python b6.py tune <name> <steps> [drop=0.2] [ema=0.999] [d=384]   b5 again with more dropout / averaged weights / a wider network (it over-fits after 3,000 rounds)
  python b6.py prep    the instrument features per chart -> data/critic/<split>_stems.pkl      CPU"""
import sys, pickle, argparse, pathlib, numpy as np
sys.path.insert(0, "src")
import bars, halfbar, critic
def stem_feats(r, s, c):
    """[bars, 48, 4] float16: each instrument's loudness rise at every position, in standard deviations of the song (clipped), or None."""
    f = pathlib.Path(f"data/hear/stems/{s['id']}.npy")
    if not f.exists(): return None
    st = np.load(f, mmap_mode="r"); z = np.stack([np.asarray(st[:, k * 22 + 21], np.float32) for k in range(4)], 1); z = (z - z.mean(0)) / (z.std(0) + 1e-6)
    nb = len(r["pat"]); gb = 4 * r["b0"] + np.arange(nb * 48) / 12.0; spb = 60 / c["bpm_max"]; rb, rt = c["beat"], c["t"]; t = np.interp(gb, rb, rt)      # as bars.bar_view
    t = np.where(gb < rb[0], rt[0] - (rb[0] - gb) * spb, np.where(gb > rb[-1], rt[-1] + (gb - rb[-1]) * spb, t)); fr = np.clip(np.round(t * 100).astype(int) + s["lag"], 0, len(z) - 1)
    return (np.clip(np.stack([bars.near(z[:, k], fr) for k in range(4)], 1), -2, 6) / 2).reshape(nb, 48, 4).astype(np.float16)
if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "prep":
        for split in ("val", "train"):
            F = [stem_feats(r, s, c) for r, s, c in critic.rows_charts(split)]; pickle.dump(F, open(critic.DATA / f"{split}_stems.pkl", "wb")); print(split, sum(x is not None for x in F), "of", len(F), "charts have separated instruments", flush=True)
    else:
        bars.DATA = "data/bars24h"; bars.CTX = 128; P = 24; steps = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 4000
        def more_stems(tr, va, P):
            for rows, split in ((tr, "train"), (va, "val")):
                for r, f in zip(rows, pickle.load(open(critic.DATA / f"{split}_stems.pkl", "rb"))):
                    n = len(r["pat"]); x = np.zeros((n, 4 * P + 1), np.float32)
                    if f is not None: x[:, :4 * P] = f.reshape(n, -1); x[:, -1] = 1
                    r["below"] = np.concatenate([r["below"], x], 1)
        def more_own(tr, va, P):
            fake = pickle.load(open(critic.DATA / "train_fake.pkl", "rb")); songs = {}
            for i, r in enumerate(tr): songs.setdefault(r["song"], []).append(i)
            n = 0
            for i, r in enumerate(tr):
                lower = [j for j in songs[r["song"]] if tr[j]["meter"] < r["meter"]]
                if i in fake and lower:
                    j = max(lower, key=lambda j: tr[j]["meter"])
                    if j in fake: r["below_own"] = bars.below_feats(halfbar.halves(fake[j]["b5_pat"]), tr[j]["b0"], tr[j]["meter"], len(r["pat"]), r["b0"], P); n += 1
            print(n, "training charts can be shown the model's own easier chart", flush=True)
            inputs = bars.inputs; rng = np.random.default_rng(1)
            bars.inputs = lambda r, tok, V, a, b: inputs(dict(r, below=r["below_own"]) if "below_own" in r and r["below"].any() and rng.random() < 0.5 else r, tok, V, a, b)
        def more_ahead(tr, va, P):                                  # b8: what the timing model and the loudness curve say about the four half bars after the next one
            for r in tr + va:                                       # (b5 sees this half bar and the next; a charter knows what is coming)
                f = r["feats"].astype(np.float32) * np.array([1 / 3, 1 / 2, 1], np.float32); n = len(f)
                r["below"] = np.concatenate([r["below"]] + [np.concatenate([f[k:], np.zeros_like(f[:k])]).reshape(n, -1) for k in (2, 3, 4, 5)], 1)
        def only_separated(tr, va, P):                              # the clean pair: the same 1,689 separated training charts, with and without
            F = pickle.load(open(critic.DATA / "train_stems.pkl", "rb")); keep = [r for r, f in zip(tr, F) if f is not None]
            if cmd == "sub":
                more_stems(tr, va, P); keep = [r for r, f in zip(tr, F) if f is not None]
            tr[:] = keep; print(len(tr), "training charts (separated songs only)", "with" if cmd == "sub" else "without", "the instrument features", flush=True)
        if cmd == "tune":                                           # python b6.py tune <name> <steps> [drop=0.2] [ema=0.999] [d=384] [layers=6]: b5 with other training settings
            import json
            kv = {k: json.loads(v) for k, v in (x.split("=") for x in sys.argv[4:])}; steps = int(sys.argv[3])
            bars.train(argparse.Namespace(name=sys.argv[2], grid=24, styles_from="b1", link=True, steps=steps, batch=64, lr=5e-4, device="mps", train_on="train", **kv)); sys.exit()
        name, more = {"stems": ("b6", more_stems), "own": ("b7", more_own), "sub": ("b6s", only_separated), "subplain": ("b6p", only_separated), "ahead": ("b8", more_ahead)}[cmd]
        bars.train(argparse.Namespace(name=name, grid=24, styles_from="b1", link=True, steps=steps, batch=64, lr=5e-4, device="mps", train_on="train", more=more))
