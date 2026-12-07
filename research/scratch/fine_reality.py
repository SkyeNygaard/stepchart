"""12-07, Skye: "I do sometimes want steps closer than 16th note, but mostly on slower songs, and I don't want too many in a
row, I want to reflect reality seen in high level songs in data." What do human charts do? Per family (official DDR
arcade + home, community, ITG), song tempo and level: how many charts have steps closer than a 16th note (under a quarter
beat after the step before), how many per 1000 steps, how many come in a row, how fast they are in seconds, and the number
f16 is told (the square root of the share of stepped half bars that hold one). Steady-tempo single charts only (no tempo
changes or stops), all splits except "copy". Reads data/index.pkl only.
  python research/scratch/fine_reality.py                 the tables (humans, then writers f14 f16)
  python research/scratch/fine_reality.py writers f16 f16t  the writers' table for these
  python research/scratch/fine_reality.py target          runs/meta_f16t.json = f16 + "fill_fine" (NOTEBOOK 12-07 "Step 1")"""
import pickle, numpy as np

FAM = {"ddr_ac": "DDR", "ddr_cs": "DDR", "community": "community", "itg": "ITG"}
TEMPO = ((0, 100), (100, 130), (130, 160), (160, 999))
LEVELS = ((8, 12), (13, 15), (16, 19))


def measure(beat, t):
    """steps (a jump once) closer than a quarter beat: count, longest run of them in a row, their gaps in seconds, and
    the share of stepped half bars holding one (the told number before its square root)"""
    b = np.round(np.asarray(beat, float) * 24); b, i = np.unique(b, return_index=True); t = np.asarray(t, float)[i]
    close = np.diff(b) < 6                                   # this step under a quarter beat after the one before
    run = best = 0
    for c in close: run = run + 1 if c else 0; best = max(best, run)
    half = (b // 48).astype(int); stepped = np.unique(half); hit = np.unique(half[1:][close])   # (half bar of the later step)
    return int(close.sum()), best, np.diff(t)[close], len(hit) / max(len(stepped), 1), len(b)


def humans():
  R = {}
  for s in pickle.load(open("data/index.pkl", "rb")):
      if s["split"] == "copy": continue
      fam = FAM.get(s["style"])
      for c in s["charts"]:
          if c["slot"] > 4 or c["n_bpm_changes"] or c["n_stops"] or fam is None: continue
          lv = c.get("level", c["meter"]); bpm = c["bpm_max"]
          L = next((l for l in LEVELS if l[0] <= lv <= l[1]), None); T = next((x for x in TEMPO if x[0] <= bpm < x[1]), None)
          if L is None or T is None: continue
          st = np.asarray(c["is_step"], bool)
          if st.sum() < 50: continue
          R.setdefault((fam, T, L), []).append(measure(np.asarray(c["beat"])[st], np.asarray(c["t"])[st]))

  print("charts with any % | per 1000 steps | in charts that have any: median and 90th-percentile longest run in a row | "
        "median gap in seconds | told number (sqrt of share of half bars), median over all charts / over charts with any")
  for fam in ("DDR", "community", "ITG"):
      print(f"\n{fam}")
      for L in LEVELS:
          for T in TEMPO:
              v = R.get((fam, T, L), [])
              if len(v) < 20: continue
              n, run, gaps, share, steps = zip(*v); n = np.array(n); run = np.array(run); share = np.array(share); has = n > 0
              g = np.concatenate([x for x in gaps if len(x)]) if has.any() else np.array([np.nan])
              print(f"  levels {L[0]:2d}-{L[1]:2d}, {T[0]:3d}-{T[1] if T[1] < 999 else '':3} BPM ({len(v):4d} charts): {100 * has.mean():5.1f}% | "
                    f"{1000 * n.sum() / sum(steps):5.1f} | run {np.median(run[has]) if has.any() else 0:3.0f} / {np.percentile(run[has], 90) if has.any() else 0:3.0f} | "
                    f"{np.nanmedian(g):.3f} s | told {np.median(np.sqrt(share)):.2f} / {np.median(np.sqrt(share[has])) if has.any() else 0:.2f}")


def writers(names=("f14", "f16")):
    """the same measures for what the writers wrote: the 62 arcade validation songs (3 draws each, tempo from the human
    chart) beside their human charts, and Skye's videos (tempo from the written chart's beat grid)"""
    import sys, pathlib; sys.path[:0] = ["src", "research/scratch"]
    from spam_table import gen
    songs = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}; W = {}
    for n in names:
        for k in range(3):
            for d in sorted(pathlib.Path(f"runs/eval_{n}s{k}_val").iterdir()):
                sm = next(d.glob("*.sm"), None)
                if sm is None or d.name not in songs: continue
                g = gen(sm)
                for c in songs[d.name]["charts"]:
                    lv = c.get("level", c["meter"]); L = next((l for l in LEVELS if l[0] <= lv <= l[1]), None)
                    T = next((x for x in TEMPO if x[0] <= c["bpm_max"] < x[1]), None)
                    if c["slot"] > 4 or L is None or T is None or lv not in g: continue
                    t, b = g[lv]; W.setdefault((n, T, L), []).append(measure(b, t))
                    if n == names[0] and k == 0:
                        st = np.asarray(c["is_step"], bool); W.setdefault(("human", T, L), []).append(measure(np.asarray(c["beat"])[st], np.asarray(c["t"])[st]))
        V = [pathlib.Path("runs/vid1203/f14" if n == "f14" else f"runs/videos_{n}")] + [pathlib.Path(f"runs/videos_{n}_s{k}") for k in (1, 2)]   # (12-07: other draws, VIDEO_SEED)
        for d in sorted(p for v in V if v.exists() for p in v.iterdir() if p.is_dir()):
            sm = next(d.glob("*.sm"), None)
            if sm is None: continue
            from preview import chart_json
            bt = np.array([x[0] for x in chart_json(sm)["beats"]]); bpm = 60 / np.median(np.diff(bt))
            T = next((x for x in TEMPO if x[0] <= bpm < x[1]), None)
            for lv, (t, b) in gen(sm).items():
                L = next((l for l in LEVELS if l[0] <= lv <= l[1]), None)
                if L and T: W.setdefault((n + " videos", T, L), []).append(measure(b, t))
    print("\nwriters (62 arcade validation songs, 3 draws; videos, every draw found): charts with any % | per 1000 steps | longest run in a row, median / 90th pct, in charts with any")
    for L in LEVELS:
        for T in TEMPO:
            row = []
            for w in ("human",) + names + tuple(n + " videos" for n in names):
                v = W.get((w, T, L), [])
                if not v: continue
                n_, run, _, _, steps = zip(*v); n_ = np.array(n_); run = np.array(run); has = n_ > 0
                row.append(f"{w} ({len(v)}) {100 * has.mean():.0f}% {1000 * n_.sum() / sum(steps):.1f} run {np.median(run[has]) if has.any() else 0:.0f}/{np.percentile(run[has], 90) if has.any() else 0:.0f}")
            if row: print(f"  levels {L[0]:2d}-{L[1]:2d}, {T[0]:3d}-{T[1] if T[1] < 999 else '':3} BPM: " + " | ".join(row))


def target(out="runs/meta_f16t.json", bpm=(100, 130, 160), levels=(8, 13, 16)):
    """writer.fine_told's table: per level band and tempo band, 40 evenly spaced values of the told number over official
    DDR charts of the training split (the 62 test songs are validation, not in it); a group under 20 charts takes the next
    faster tempo band's. Written into a copy of f16's settings."""
    import json
    V = {}
    for s in pickle.load(open("data/index.pkl", "rb")):
        if s["split"] != "train" or s["style"] not in ("ddr_ac", "ddr_cs"): continue
        for c in s["charts"]:
            st = np.asarray(c["is_step"], bool)
            if c["slot"] > 4 or c["n_bpm_changes"] or c["n_stops"] or st.sum() < 50: continue
            k = (int(np.searchsorted(levels, c.get("level", c["meter"]), "right")), int(np.searchsorted(bpm, c["bpm_max"], "right")))
            V.setdefault(k, []).append(np.sqrt(measure(np.asarray(c["beat"])[st], np.asarray(c["t"])[st])[3]))
    q = [[None] * (len(bpm) + 1) for _ in range(len(levels) + 1)]
    for i in range(len(levels) + 1):
        for j in range(len(bpm) + 1):
            jj = next(x for x in range(j, len(bpm) + 1) if len(V.get((i, x), [])) >= 20)
            q[i][j] = [round(float(x), 4) for x in np.quantile(V[(i, jj)], (np.arange(40) + 0.5) / 40, method="inverted_cdf")]
            print(f"levels band {i}, tempo band {j}: {len(V.get((i, j), []))} charts, uses band {jj}: any {np.mean(np.array(q[i][j]) > 0):.0%}")
    m = json.load(open("runs/meta_f16.json")); m["fill_fine"] = {"bpm": list(bpm), "levels": list(levels), "q": q}
    json.dump(m, open(out, "w"), indent=1); print("wrote", out)


if __name__ == "__main__":
    import sys
    if sys.argv[1:2] == ["target"]: target()
    elif sys.argv[1:2] == ["writers"]: writers(tuple(sys.argv[2:]))
    else: humans(); writers()
