"""12-03: how the site's four writers differ on Skye's own videos (NOTEBOOK "How the four writers differ, on Skye's videos").
Reads runs/vid1203/<id>/<song>/*.sm (research/scratch/videos_all4.sh: every video written by each writer with today's
settings) and each video's features (runs/videos/_feat: the beat finder's sureness, loudness, sound starts).
  python research/scratch/writers_compare.py       -> runs/writers_compare.txt, runs/writers_compare.json, runs/writers_compare.png
Measures are src/flow.py's (the chart critic and music_fit) plus pace, endings and steps in the stretches video_marks.py
marks as having no beat or being quiet. One number per song and level; the table gives each writer's median over songs."""
import sys, json, pathlib, numpy as np
sys.path[:0] = ["src", "research/scratch"]
from preview import chart_json
import flow, video_marks as vm

W = {"f10d": "Classic", "f11": "Breather", "f13": "Steady", "f14": "Flow", "f10d_s1": "Classic again"}   # the last: Classic's second draw (VIDEO_SEED=1), how much a draw alone moves a number
WP = [w for w in W if w != "f10d_s1"]   # the picture shows the four writers
LEVELS = (5, 9, 13, 17)
ROOT = pathlib.Path("runs/vid1203")
SONGS = sorted(p.name for p in (ROOT / "f10d").iterdir() if p.is_dir())

# (key in the measures, plain name, how to read it)
SHOW = [("pace", "steps a second", "{:.2f}"),
        ("first", "first step, seconds into the song", "{:.1f}"),
        ("tail", "seconds from the last step to the end", "{:.1f}"),
        ("nobeat", "pace where there is no beat, % of the chart's own pace", "{:.0f}"),
        ("quiet", "pace in quiet parts with a beat, % of own pace", "{:.0f}"),
        ("steps per 10 s follow the song's intensity (-1..1)", "busy where the song is intense (-1..1)", "{:.2f}"),
        ("steps per 10 s: spread (std / mean)", "how much the pace changes through the song", "{:.2f}"),
        ("steps on an audible sound start, %", "steps on a sound you can hear start, %", "{:.0f}"),
        ("longest run of steps under 0.17 s apart, steps", "longest fast burst (steps under 0.17 s apart)", "{:.0f}"),
        ("steps inside runs of 5+ fast steps, %", "steps inside fast bursts of 5+, %", "{:.1f}"),
        ("on quarter notes, %", "on the beat, %", "{:.0f}"),
        ("on 8th notes, %", "on half beats, %", "{:.0f}"),
        ("on 16th notes, %", "on quarter beats (16ths), %", "{:.0f}"),
        ("on triplet or swung positions, %", "on triplet or swung positions, %", "{:.1f}"),
        ("jumps", "jumps, % of steps", "{:.1f}"),
        ("holds, % of steps", "freezes, % of steps", "{:.1f}"),
        ("hold_beats", "freeze length, beats (median)", "{:.1f}"),
        ("repeat_bars", "bars repeating an earlier bar's rhythm, %", "{:.0f}"),
        ("different bar rhythms per 100 bars", "different bar rhythms per 100 bars", "{:.0f}"),
        ("repeated-rhythm bars with identical arrows, %", "repeated rhythms with the same arrows, %", "{:.0f}"),
        ("fast double steps per 100 steps", "awkward same-foot steps per 100", "{:.1f}"),
        ("crossed-leg steps per 100", "crossovers per 100 steps", "{:.1f}"),
        ("fast same-panel repeats per 100", "fast same-arrow repeats per 100", "{:.1f}"),
        ("back-and-forth between two panels (A-B-A), % of steps", "back-and-forth between two arrows, %", "{:.0f}"),
        ("rests of 2+ beats, per 100 beats", "rests of 2+ beats, per 100 beats", "{:.1f}")]


def measures(d, c, z, R, k):
    t, beat, state = flow.from_notes(d, c)
    if len(t) < 8: return None
    m = {**flow.critique(t, beat, state), **flow.music_fit(t, z["ev"], z["arc"])}
    T = len(z["arc"]) / 100.0; pace = len(t) / T
    m.update(pace=pace, first=float(t[0]), tail=T - float(max(n[3] for n in c["notes"])),
             jumps=100 * float(np.mean((state > 0).sum(1) >= 2)),
             hold_beats=float(np.median([np.interp(n[3], [b[0] for b in d["beats"]], range(len(d["beats"]))) - np.interp(n[0], [b[0] for b in d["beats"]], range(len(d["beats"]))) for n in c["notes"] if n[3] > n[0]] or [np.nan])),
             repeat_bars=100 * m["bars that repeat an earlier bar's rhythm"] / max((beat[-1] - beat[0]) / 4, 1))
    for kind, key in (("N", "nobeat"), ("q", "quiet")):            # steps in the stretches marked, against the chart's own pace
        sec = [(a, b) for kk, a, b in vm.stretches(k, R) if kk == kind]
        if sec:
            n = sum(((t >= a) & (t < b)).sum() for a, b in sec); s = sum(min(b, T) - a for a, b in sec)
            m[key] = 100 * n / max(s, 1e-6) / pace
    return m


def main():
    rows = {}                                                     # (writer, song, level) -> measures
    for song in SONGS:
        z = np.load(vm.FEAT / f"{song}.npz"); R, _ = vm.windows(z); k = vm.kinds(R)
        for w in W:
            sm = next((ROOT / w / song).glob("*.sm"), None)
            if sm is None: continue                                  # the control may not be written yet
            d = chart_json(sm)
            for c in d["charts"]:
                if c["meter"] in LEVELS:
                    m = measures(d, c, z, R, k)
                    if m: rows[(w, song, c["meter"])] = m
    out = []
    say = out.append
    say(f"How the four writers differ on Skye's {len(SONGS)} videos: each writer's median over the songs (in brackets: the middle half of songs)")
    for lv in LEVELS:
        say(f"\n== level {lv}" + "".join(f"{W[w]:>22s}" for w in W))
        for key, name, fmt in SHOW:
            cells = []
            for w in W:
                v = np.array([rows[(w, s, lv)].get(key, np.nan) for s in SONGS if (w, s, lv) in rows], float); v = v[~np.isnan(v)]
                cells.append(f"{fmt.format(np.median(v))} ({fmt.format(np.percentile(v, 25))}-{fmt.format(np.percentile(v, 75))})" if len(v) else "-")
            say(f"  {name[:58]:58s}" + "".join(f"{c:>22s}" for c in cells))
    # song by song against Classic: the median difference, and in how many songs the writer is higher. "Classic again" is
    # the yardstick: a difference no bigger than its own is what a second draw by the same writer gives.
    for lv in (9, 13):
        say(f"\n== level {lv}, song by song against Classic: median difference (songs where higher / of songs)" + "".join(f"{W[w]:>20s}" for w in W if w != "f10d"))
        for key, name, fmt in SHOW:
            cells = []
            for w in W:
                if w == "f10d": continue
                pr = [(rows[(w, s, lv)].get(key, np.nan), rows[("f10d", s, lv)].get(key, np.nan)) for s in SONGS if (w, s, lv) in rows and ("f10d", s, lv) in rows]
                dd = np.array([x - y for x, y in pr if not (np.isnan(x) or np.isnan(y))])
                cells.append(f"{'+' if len(dd) and np.median(dd) > 0 else ''}{fmt.format(np.median(dd))} ({(dd > 0).sum()}/{len(dd)})" if len(dd) else "-")
            say(f"  {name[:58]:58s}" + "".join(f"{c:>20s}" for c in cells))
    # per song, level 13: where the writers part ways most (pace and breaks)
    say("\n== per song, level 13: steps a second | pace where there is no beat, % of own pace")
    for s in SONGS:
        say(f"  {s[:40]:40s}" + "".join(f"{W[w]:>9s} {rows[(w, s, 13)]['pace']:.2f} {rows[(w, s, 13)].get('nobeat', np.nan):4.0f}" for w in W if (w, s, 13) in rows))
    txt = "\n".join(out); print(txt)
    pathlib.Path("runs/writers_compare.txt").write_text(txt + "\n")
    json.dump({f"{w}|{s}|{lv}": {k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in m.items() if isinstance(v, (int, float))} for (w, s, lv), m in rows.items()},
              open("runs/writers_compare.json", "w"))


def picture(passages=(("Childish Gambino Bonfire", 13, 60.0), ("Olivia Rodrigo good 4 u", 13, 45.0)), long=("Mike D Tiny Desk Concert", 13, 0, 480)):
    """runs/writers_compare.png: (top) steps per 5 s by each writer through the start of a long video, the stretches with no
    beat shaded; (below) 10-second passages drawn as arrows, one column per writer."""
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    COL = {4: "#d92743", 8: "#2a62e0", 12: "#8a3fe0", 16: "#e0a514", 24: "#d63fa6", 32: "#e0741f", 48: "#1fb3b3"}
    fig = plt.figure(figsize=(13, 10.5)); gs = fig.add_gridspec(2, 1 + len(passages) * 0, height_ratios=[1, 1.5], hspace=0.28)
    song, lv, a, b = long; z = np.load(vm.FEAT / f"{song}.npz"); R, _ = vm.windows(z); k = vm.kinds(R)
    ax = fig.add_subplot(gs[0]); edges = np.arange(a, b + 5, 5)
    for i, w in enumerate(WP):
        d = chart_json(next((ROOT / w / song).glob("*.sm"))); c = next(c for c in d["charts"] if c["meter"] == lv)
        t = np.array(sorted({n[0] for n in c["notes"]})); ax.plot(edges[:-1] + 2.5, np.histogram(t, edges)[0] / 5, lw=1.6, label=W[w])
    for kk, x0, x1 in vm.stretches(k, R):
        if kk == "N" and x0 < b: ax.axvspan(x0, min(x1, b), color="0.85", zorder=0)
    ax.set_xlim(a, b); ax.set_xticks(range(a, b + 1, 60)); ax.set_xticklabels([f"{x // 60}:{x % 60:02d}" for x in range(a, b + 1, 60)])
    ax.set_ylabel("steps a second"); ax.legend(ncol=4, frameon=False, loc="upper left")
    ax.set_title(f"{song.replace('Mike D ', 'Mike D, ')}, level {lv}: how busy each writer is (grey: no beat to be heard - talk, applause, a break)", loc="left", fontsize=11)
    grp = gs[1].subgridspec(1, len(passages), wspace=0.18)
    for j, (song, lv, t0) in enumerate(passages):
        sub = grp[j].subgridspec(1, len(WP), wspace=0.15)
        for i, w in enumerate(WP):
            ax = fig.add_subplot(sub[i]); d = chart_json(next((ROOT / w / song).glob("*.sm"))); c = next(c for c in d["charts"] if c["meter"] == lv)
            for bt, down in d["beats"]:
                if t0 <= bt <= t0 + 10: ax.axhline(bt, color="0.6" if down else "0.88", lw=0.8 if down else 0.5, zorder=0)
            for tn, col, q, te in c["notes"]:
                if t0 <= tn <= t0 + 10:
                    if te > tn: ax.plot([col, col], [tn, min(te, t0 + 10)], color="#3fd07e", lw=6, alpha=0.5, solid_capstyle="round")
                    ax.plot(col, tn, "o", ms=7, color=COL.get(q, "#7a8090"))
            ax.set_ylim(t0 + 10, t0); ax.set_xlim(-0.6, 3.6); ax.set_xticks(range(4)); ax.set_xticklabels(["←", "↓", "↑", "→"])
            ax.set_yticks([]) if i else ax.set_yticks(np.arange(t0, t0 + 10.1, 2)); ax.set_title(W[w], fontsize=10)
            if i == 0: ax.set_ylabel(f"{song}, level {lv}\nseconds", fontsize=9)
    fig.text(0.5, 0.02, "Below: 10 seconds of each song as each writer charted it, time running down. Dot colour is the note value as in the game "
             "(red on the beat, blue half beats, yellow quarter beats, purple triplets); green bars are freezes; dark lines are bar starts.", ha="center", fontsize=9)
    fig.savefig("runs/writers_compare.png", dpi=110, bbox_inches="tight"); print("runs/writers_compare.png")


if __name__ == "__main__":
    picture() if "png" in sys.argv[1:] else main()
