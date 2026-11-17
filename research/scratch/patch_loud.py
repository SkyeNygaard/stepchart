"""Patch src/bars.py, src/halfbar.py, src/generate.py for the rhythm network's two new things to learn from (NOTEBOOK, "Plan,
rules written before running", 5:20 pm): (A) a fourth input per position, how far below the song's typical level the mix is;
(B) extra training charts made from songs with the drums turned down. Backward compatible: a network trained on three inputs
(b5) gets exactly what it got before - the fourth is computed only for a network whose stock says C = 4.
  python research/scratch/patch_loud.py      (apply once; refuses if any piece is not found exactly once)"""
import pathlib

def sub(path, pairs):
    p = pathlib.Path(path); s = p.read_text()
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:80], s.count(a)); s = s.replace(a, b)
    p.write_text(s); print("patched", path)

sub("src/bars.py", [
("""def position_feats(prob, z, fr, P):
    \"\"\"What is known about each position [bars, P, 3]: the timing model's log-odds of a step, the loudness rise, and
    "something audibly starts here" (rise above 0.5).\"\"\"
    p = np.clip(near(prob, fr), 1e-4, 1 - 1e-4); zz = near(z, fr)
    return np.stack([np.log(p / (1 - p)), np.clip(zz, -2, 6), zz > 0.5], 1).reshape(-1, P, 3).astype(np.float16)
""",
"""def level_below(mel, T):
    \"\"\"How far below the song's typical level the mix is, per 10 ms frame, in dB-like units (mean log-mel, 0.5 s smoothed,
    against its median; 0..30). The fourth input of a rhythm network with C = 4: onset_z is relative to the song, and in
    near-silence it is noise (Wesley's Theory: 12 steps over a quiet intro; human charts put 0 of 72,272 validation steps
    where the mix is 15 dB below the song's typical level).\"\"\"
    m = np.asarray(mel, np.float32).mean(1); lv = np.convolve(np.pad(m, 25, "edge"), np.ones(50, np.float32) / 50, "valid")[:len(m)] * (10 / np.log(10))
    d = np.clip(np.median(lv) - lv, 0, 30).astype(np.float32)
    return np.concatenate([d, np.zeros(max(T - len(d), 0), np.float32)])[:T]


SCALE = np.array([1 / 3, 1 / 2, 1, 1 / 10], np.float32)          # each input's scale on the way into the network (C = 3 uses the first three)


def position_feats(prob, z, fr, P, low=None):
    \"\"\"What is known about each position [bars, P, 3]: the timing model's log-odds of a step, the loudness rise, and
    "something audibly starts here" (rise above 0.5); with low (level_below), a fourth: how far below the song's
    typical level the mix is there.\"\"\"
    p = np.clip(near(prob, fr), 1e-4, 1 - 1e-4); zz = near(z, fr)
    f = [np.log(p / (1 - p)), np.clip(zz, -2, 6), zz > 0.5] + ([np.asarray(low)[np.asarray(fr)]] if low is not None else [])
    return np.stack(f, 1).reshape(-1, P, len(f)).astype(np.float16)
"""),
("def bar_view(c, lag, prob, z, P=48):", "def bar_view(c, lag, prob, z, P=48, low=None):"),
("    return position_feats(prob, z, fr, P), pat, b0\n", "    return position_feats(prob, z, fr, P, low), pat, b0\n"),
("""def prep(dev, splits=("val", "test", "train")):""",
 """def prep(dev, splits=("val", "test", "train"), loud=False, dd_splits=()):
    \"\"\"loud: feats with the fourth input (level_below). dd_splits: for the songs of these splits that have separated parts
    (data/hear/stems), every chart a second time with the drums turned all the way down (drumdrop.without) - timing model,
    loudness rise and level all from that version, the human chart unchanged as the answer; such rows carry dd=True.\"\"\""""),
("""            mel, beat = song_inputs(s); z = onset_z(mel, mel.shape[0])
            for c in s["charts"]:
                if c["slot"] > 4 or c["n_stops"] or c["is_step"].sum() < 16:
                    continue
                pack, meter, _ = condition(s, c, "level", key)
                prob = predict3(model, mel, beat, c["slot"], STYLES[s["style"]], dev, pack, meter)
                feats, pat, b0 = bar_view(c, s["lag"], prob, z, 48)
                rows.append(dict(song=s["id"], slot=c["slot"], meter=meter, pack=pack, style=STYLES[s["style"]], gold=bool(s.get("gold")),
                                 q=float(s.get("q", 1.0)), feats=feats, feats16=bar_view(c, s["lag"], prob, z, 16)[0], pat=pat, b0=b0))""",
"""            mel, beat = song_inputs(s); st = pathlib.Path(f"data/hear/stems/{s['id']}.npy")
            versions = [(np.asarray(mel, np.float32), False)]
            if split in dd_splits and st.exists():
                from drumdrop import without
                versions.append((without(mel, np.load(st, mmap_mode="r")), True))
            for m, dd in versions:
                z = onset_z(m, m.shape[0]); low = level_below(m, m.shape[0]) if loud else None
                for c in s["charts"]:
                    if c["slot"] > 4 or c["n_stops"] or c["is_step"].sum() < 16:
                        continue
                    pack, meter, _ = condition(s, c, "level", key)
                    prob = predict3(model, m, beat, c["slot"], STYLES[s["style"]], dev, pack, meter)
                    feats, pat, b0 = bar_view(c, s["lag"], prob, z, 48, low)
                    rows.append(dict(song=s["id"], slot=c["slot"], meter=meter, pack=pack, style=STYLES[s["style"]], gold=bool(s.get("gold")),
                                     q=float(s.get("q", 1.0)), feats=feats, feats16=bar_view(c, s["lag"], prob, z, 16, low)[0], pat=pat, b0=b0, dd=dd))"""),
("""    tr, va = ([view(r, P) for r in pickle.load(open(f"{DATA}/{x}.pkl", "rb"))] for x in (a.train_on, "val"))""",
 """    tr, va = ([view(r, P) for r in pickle.load(open(f"{DATA}/{x}.pkl", "rb")) if not (getattr(a, "no_dd", False) and r.get("dd"))] for x in (a.train_on, "val"))
    if getattr(a, "channels", None):                              # a control on the same data: only the first `channels` inputs per position
        tr, va = ([dict(r, feats=r["feats"][..., :a.channels]) for r in x] for x in (tr, va))"""),
("        f = r[\"feats\"].astype(np.float32) * np.array([1 / 3, 1 / 2, 1], np.float32)\n",
 "        f = r[\"feats\"].astype(np.float32) * SCALE[:r[\"feats\"].shape[-1]]\n"),
("def build(V, n_packs, P=16, extra=0, d=256, layers=6, heads=4, drop=0.1):", "def build(V, n_packs, P=16, extra=0, d=256, layers=6, heads=4, drop=0.1, C=3):"),
("self.feat, self.prev, self.ref, self.refsim = nn.Linear(6 * P + extra, d),", "self.feat, self.prev, self.ref, self.refsim = nn.Linear(2 * C * P + extra, d),"),
("""    model = build(len(ck["vocab"]), ck["n_packs"], ck["P"], ck["extra"], *ck.get("shape", (256, 6))).to(dev).eval(); model.load_state_dict(ck["model"])""",
 """    model = build(len(ck["vocab"]), ck["n_packs"], ck["P"], ck["extra"], *ck.get("shape", (256, 6)), C=int(ck.get("C", 3))).to(dev).eval(); model.load_state_dict(ck["model"])"""),
("""    model = build(V, len(PACK_INDEX), P, extra, *shape, drop=getattr(a, "drop", 0.1)).to(dev)""",
 """    C = int(tr[0]["feats"].shape[-1])                              # inputs per position: 3, or 4 with level_below
    model = build(V, len(PACK_INDEX), P, extra, *shape, drop=getattr(a, "drop", 0.1), C=C).to(dev)"""),
(""""step": step, "val": r.tolist(), "P": P, "extra": extra, "shape": shape}, out / "best.pt")""",
 """"step": step, "val": r.tolist(), "P": P, "extra": extra, "shape": shape, "C": C}, out / "best.pt")"""),
("""np.savez(out / "stock.npz", vocab=vocab, share=st["share"], P=P, by_slot=by_slot(tr, V), extra=extra)""",
 """np.savez(out / "stock.npz", vocab=vocab, share=st["share"], P=P, by_slot=by_slot(tr, V), extra=extra, C=C)"""),
("        f = c[\"feats\"].astype(np.float32) * np.array([1 / 3, 1 / 2, 1], np.float32)    # function's time, and more in a browser\n",
 "        f = c[\"feats\"].astype(np.float32) * SCALE[:c[\"feats\"].shape[-1]]    # function's time, and more in a browser\n"),
])

sub("src/halfbar.py", [
("""    elif cmd == "prep":
        pathlib.Path("data/bars24h").mkdir(exist_ok=True)
        for split in ("val", "train"):
            rows = pickle.load(open(f"data/bars48/{split}.pkl", "rb"))
            out = [dict(song=r["song"], slot=r["slot"], meter=r["meter"], pack=r["pack"], style=r["style"], gold=r["gold"], q=r["q"], b0=2 * r["b0"],
                        feats=np.ascontiguousarray(r["feats"]).reshape(-1, 24, 3), pat=halves(r["pat"])) for r in rows]
            assert all((whole(o["pat"]) == np.asarray(r["pat"])).all() for o, r in zip(out[:200], rows[:200]))
            pickle.dump(out, open(f"data/bars24h/{split}.pkl", "wb")); print(split, len(out), "charts", flush=True)
    elif cmd == "train":
        bars.DATA = "data/bars24h"; bars.CTX = 128
        bars.train(argparse.Namespace(name="b5", grid=24, styles_from="b1", link=True, steps=int(sys.argv[2]) if len(sys.argv) > 2 else 6000, batch=64, lr=5e-4, device="mps", train_on="train"))""",
"""    elif cmd == "prep":                                         # prep [from, default data/bars48] [to, default data/bars24h]
        src, dst = (sys.argv[2:4] + ["data/bars48", "data/bars24h"][len(sys.argv[2:4]):])[:2]; pathlib.Path(dst).mkdir(exist_ok=True)
        for split in ("val", "train"):
            rows = pickle.load(open(f"{src}/{split}.pkl", "rb"))
            out = [dict(song=r["song"], slot=r["slot"], meter=r["meter"], pack=r["pack"], style=r["style"], gold=r["gold"], q=r["q"], b0=2 * r["b0"], dd=r.get("dd", False),
                        feats=np.ascontiguousarray(r["feats"]).reshape(-1, 24, r["feats"].shape[-1]), pat=halves(r["pat"])) for r in rows]
            assert all((whole(o["pat"]) == np.asarray(r["pat"])).all() for o, r in zip(out[:200], rows[:200]))
            pickle.dump(out, open(f"{dst}/{split}.pkl", "wb")); print(split, len(out), "charts", flush=True)
    elif cmd == "train":                                        # train [steps] [name, default b5] [data, default data/bars24h] [no-dd]
        steps, name, data = (sys.argv[2:5] + ["6000", "b5", "data/bars24h"][len(sys.argv[2:5]):])[:3]
        bars.DATA = data; bars.CTX = 128
        bars.train(argparse.Namespace(name=name, grid=24, styles_from="b1", link=True, steps=int(steps), batch=64, lr=5e-4, device="mps", train_on="train",
                                      no_dd="no-dd" in sys.argv, channels=3 if "c3" in sys.argv else None))   # no-dd: leave out the drums-down charts
                                                                                                              # (bars.prep dd_splits); c3: hide the level input"""),
])

sub("src/generate.py", [
("""    z = bars.onset_z(mel, T)
    if lift is not None:""",
 """    z = bars.onset_z(mel, T)
    low = bars.level_below(mel, T) if "C" in stock and int(stock["C"]) == 4 else None   # a network trained with the mix's level as a fourth input
    if lift is not None:"""),
("""        chart = dict(feats=bars.position_feats(probs[level], z, fr, P), b0=u0,""",
 """        chart = dict(feats=bars.position_feats(probs[level], z, fr, P, low), b0=u0,"""),
])
