"""Whole-pipeline test on held-out songs: audio file in, .sm out, nothing from the human chart used except which
difficulties exist (older models) or which level numbers exist (level-based models, tested on official arcade DDR). The written file is read back with the standard `simfile` library and compared with the human chart
of the same difficulty.

  python src/endtoend.py [max songs] [test|val] [setting=value ...]     (pack=own: write each song in the style of the
                                                                        release its human chart is from, not the default's)

Reports, per difficulty: how many generated steps land within 20 ms / 50 ms of a human step (F1), and how the generated
charts compare with the human ones in density, rhythm (quarter / 8th / 16th share), jumps and holds.

What it runs (since 2026-11-17): the "only where a sound starts" filter ON, as the site has it (honest=false: off - the
path of every number recorded before that date); the levels exactly as asked (relabel=true: renumbered and thinned the
way the site shows them, so fewer charts meet a human chart of their number); and the arcade opening - the networks
are told where the song starts, as in training, where the site tells them "mid-song" (meta ddr_intro).
"""
import json, pathlib, pickle, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np, torch
from place import usable, prf, FPS
from arrows import load_model as load_arrows, chart_arrays, step_audio
from flow import critique, from_notes, music_fit
from generate import make, load_placer, audible, intensity
from preview import chart_json
from chart import SLOT_NAMES


def shape(times, cols, ends, q):
    """Summary of one chart from its notes: steps/second, rhythm mix, jump and hold share."""
    t = np.asarray(times); rows = np.unique(np.round(t, 3))
    n = max(len(rows), 1)
    q = np.asarray(q)
    return {"nps": len(rows) / max(rows[-1] - rows[0], 1.0), "quarter": float((q == 4).mean()), "eighth": float((q == 8).mean()),
            "sixteenth": float((q == 16).mean()), "other": float((q == 12).mean()),
            "jumps": float((len(t) - len(rows)) / n), "holds": float((np.asarray(ends) > t).sum() / n)}


if __name__ == "__main__":
    meta = dict(json.load(open("runs/meta.json")), ddr_intro=True)    # human DDR charts leave the opening empty; compare like with like
    for kv in sys.argv[3:]:                                       # try other settings without touching runs/meta.json, e.g. arrows=a4 jack_bias=1.0 rhythm=
        k, v = kv.split("=", 1)
        try:
            meta[k] = json.loads(v)
        except ValueError:
            meta[k] = v
    dev = torch.device("mps")
    models = (load_placer(meta["placer"], dev)[0], load_arrows(meta["arrows"], dev))
    split = sys.argv[2] if len(sys.argv) > 2 else "test"
    songs = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == split and usable(s)]
    by_level = "level_slots" in meta
    if by_level:     # level-based generator: test it where level numbers mean the same thing as in its default style,
        songs = [s for s in songs if s["style"] == "ddr_ac"]          # i.e. on official arcade DDR (modern scale)
    lv = lambda c: c.get("level", c["meter"])
    if len(sys.argv) > 1:
        songs = songs[:: max(len(songs) // int(sys.argv[1]), 1)][: int(sys.argv[1])]
    out = pathlib.Path("songs_eval"); shutil.rmtree(out, ignore_errors=True)
    rows, grids, ladder = [], [], []
    for i, s in enumerate(songs):
        want = sorted({lv(c) for c in s["charts"] if c["slot"] < 5 and 1 <= lv(c) <= 19}) if by_level else None
        if by_level and not want:
            continue
        st = pathlib.Path(f"data/hear/stems/{s['id']}.npy")           # the song's separated instruments, if the listening study made them
        stems = np.load(st) if st.exists() and (any(meta.get("inst_bias", ())) or meta.get("vocal_led", True)) else None
        info = make(s["audio"], title=s["id"], out=out, style=s["style"], meta=dict(meta, pack=s["pack"]) if meta.get("pack") == "own" else meta,   # pack=own: each
                    models=models, dev=dev, levels=want, honest=bool(meta.get("honest", True)), relabel=bool(meta.get("relabel", False)), crop=0, seed=int(meta.get("seed", 0)),   # song in the style of its own release, as its human chart is (seed=N: other random draws)
                    stems=stems)                                       # stems None and the settings want them: make separates the song itself
        grids.append({"id": s["id"], "steady": info["steady"], "bpm": info["bpm"]})
        written = chart_json(next(pathlib.Path(info["folder"]).glob("*.sm"))); made = written["charts"]
        mel = np.load(f"data/feat/{s['id']}.npy", mmap_mode="r")
        heard, arc = audible(np.asarray(mel, np.float32)), intensity(np.asarray(mel, np.float32))   # for the measures that hear the song (flow.music_fit)
        # the ladder: share of a chart's steps that reappear (within 10 ms) in the next harder chart of the same song
        at = lambda ts: {int(round(x * 100)) + d for x in ts for d in (-1, 0, 1)}
        hs = sorted([c for c in s["charts"] if c["slot"] < 5], key=lv); gs = sorted(made, key=lambda c: c["meter"])
        kept = lambda lo, hi: float(np.mean([int(round(x * 100)) in hi for x in lo])) if len(lo) else np.nan
        ladder.append((np.nanmean([kept(a["t"][a["is_step"]], at(b["t"][b["is_step"]])) for a, b in zip(hs[:-1], hs[1:])] or [np.nan]),
                       np.nanmean([kept([n[0] for n in a["notes"]], at([n[0] for n in b["notes"]])) for a, b in zip(gs[:-1], gs[1:])] or [np.nan])))
        gen = {c["meter"]: c for c in made} if by_level else {c["name"]: c for c in made}      # asked for by level, or by name
        for c in s["charts"]:
            g = gen.get(lv(c) if by_level else SLOT_NAMES[c["slot"]])
            if c["slot"] > 4 or g is None:
                continue
            ref = np.round((c["t"][c["is_step"]] + s["lag"] / 100) * FPS)
            est = np.unique(np.round(np.array([n[0] for n in g["notes"]]) * FPS))
            a = chart_arrays(c)
            sub = np.round(a["beat"] * 48).astype(int) % 48
            hq = np.where(sub == 0, 4, np.where(sub == 24, 8, np.where(np.isin(sub, [12, 36]), 16, 12)))
            human = {"nps": c["nps"], "quarter": float((hq == 4).mean()), "eighth": float((hq == 8).mean()), "sixteenth": float((hq == 16).mean()),
                     "other": float((hq == 12).mean()), "jumps": float(((a["state"] > 0).sum(1) > 1).mean()), "holds": float((a["state"] == 2).any(1).mean())}
            # gaps between consecutive steps, in human beats: 16th / 8th / quarter / longer (steady-tempo human charts only)
            gaps = None
            if c["n_bpm_changes"] == 0 and c["n_stops"] == 0:
                beat_len = 60 / c["bpm_max"] * FPS
                mix = lambda x: np.histogram(np.diff(x) / beat_len, [0, 0.4, 0.75, 1.5, 1e9])[0] / max(len(x) - 1, 1)
                gaps = {"human": mix(ref).tolist(), "gen": mix(est).tolist()}
            rows.append({"id": s["id"], "style": s["style"], "slot": c["slot"], "p": prf(ref, est)[0], "r": prf(ref, est)[1], "f20": prf(ref, est)[2], "f50": prf(ref, est, 5)[2], "gaps": gaps,
                         "critic": {"human": {**critique(a["t"] + s["lag"] / 100, a["beat"], a["state"], step_audio(mel, ref.astype(int))), **music_fit(a["t"] + s["lag"] / 100, heard, arc)},
                                    "gen": (lambda t, b, st: {**critique(t, b, st, step_audio(mel, np.round(t * FPS).astype(int))), **music_fit(t, heard, arc)})(*from_notes(written, g))},
                         "n_human": len(ref), "n_gen": len(est), "first_human": float(ref[0] / FPS), "first_gen": float(est[0] / FPS),
                         "human": human, "gen": shape([n[0] for n in g["notes"]], [n[1] for n in g["notes"]], [n[3] for n in g["notes"]], [n[2] for n in g["notes"]])})
        if i % 20 == 0:
            print(i, "songs done", flush=True)
    json.dump({"charts": rows, "grids": grids}, open(f"runs/endtoend_{split}.json", "w"))
    if not meta.get("keep"):
        shutil.rmtree(out, ignore_errors=True)
    print(f"\n{len(songs)} {split} songs, {len(rows)} charts generated from audio alone and read back from the .sm files")
    print(f"{'difficulty':10s} {'charts':>6s} {'F1@20ms':>8s} {'F1@50ms':>8s} | precision, recall | step count ratio, first step (s), quarter/8th/16th share, jumps, holds  (human -> generated)")
    for k in range(5):
        r = [x for x in rows if x["slot"] == k]
        if not r:
            continue
        m = lambda who, key: np.mean([x[who][key] for x in r])
        pair = lambda key: f"{m('human', key):.2f}->{m('gen', key):.2f}"
        print(f"{SLOT_NAMES[k]:10s} {len(r):6d} {np.mean([x['f20'] for x in r]):8.3f} {np.mean([x['f50'] for x in r]):8.3f} | {np.mean([x['p'] for x in r]):.3f} {np.mean([x['r'] for x in r]):.3f} | "
              f"x{np.median([x['n_gen'] / x['n_human'] for x in r]):.2f}  {np.median([x['first_human'] for x in r]):.1f}->{np.median([x['first_gen'] for x in r]):.1f}  "
              f"{pair('quarter')}/{pair('eighth')}/{pair('sixteenth')}  {pair('jumps')}  {pair('holds')}")
    print("\ngaps between consecutive steps (share of gaps that are about a 16th / 8th / quarter / longer), human -> generated")
    for k in range(5):
        r = [x["gaps"] for x in rows if x["slot"] == k and x["gaps"]]
        if r:
            h, g = np.mean([x["human"] for x in r], 0), np.mean([x["gen"] for x in r], 0)
            print(f"{SLOT_NAMES[k]:10s} " + "   ".join(f"{a:.2f}->{b:.2f}" for a, b in zip(h, g)))
    print(f"\nsteps of an easier chart that reappear in the next harder chart of the song: human {np.nanmean([a for a, _ in ladder]):.1%} -> generated {np.nanmean([b for _, b in ladder]):.1%}")
    print("\nchart critic (src/flow.py), human -> generated")
    for name, sel in (("Beginner-Medium", lambda x: x["slot"] < 3), ("Hard-Challenge", lambda x: x["slot"] >= 3)):
        r = [x["critic"] for x in rows if sel(x)]
        print(f"  {name} ({len(r)} charts)")
        for key in r[0]["human"] if r else ():
            if "bars per chart" not in key and "in between" not in key:
                print(f"    {key:62s} {np.nanmean([x['human'].get(key, np.nan) for x in r]):6.1f} -> {np.nanmean([x['gen'].get(key, np.nan) for x in r]):6.1f}")
    print(f"{'ALL':10s} {len(rows):6d} {np.mean([x['f20'] for x in rows]):8.3f} {np.mean([x['f50'] for x in rows]):8.3f}")
    steady = [x for x in rows if x["gaps"]]
    other = [x for x in rows if not x["gaps"]]
    print(f"  human chart has one steady tempo: {len(steady)} charts  F1@20ms {np.mean([x['f20'] for x in steady]):.3f}")
    print(f"  human chart has tempo changes or stops: {len(other)} charts  F1@20ms {np.mean([x['f20'] for x in other]):.3f}")
    for st in ("ddr_ac", "ddr_cs", "itg", "community"):
        r = [x for x in rows if x["style"] == st]
        print(f"  {st:10s} {len(r):4d} charts  F1@20ms {np.mean([x['f20'] for x in r]):.3f}  F1@50ms {np.mean([x['f50'] for x in r]):.3f}")
