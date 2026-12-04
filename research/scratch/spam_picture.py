"""12-04: a picture of "spam" (Skye, after playing FEEL. on Flow at level 12: "Way too many notes in quick succession";
"Your beats per second didn't seem to appropriately capture"). The measure: how long the player steps without a break,
where a break is any gap of 0.3 s or more between steps (a step every 0.3 s or faster is 3.3 a second or more, non-stop).
Steps a second averages a burst with the rest around it; this does not.
  python research/scratch/spam_picture.py      -> runs/spam_compare.png (reads only stored charts; no network runs)"""
import sys, pathlib, pickle, numpy as np
sys.path[:0] = ["src", "research/scratch"]
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from preview import chart_json
import video_marks as vm

GAP = 0.3
COL = {"f10d": "#257de0", "f11": "#f47230", "f13": "#00b894", "f14": "#ec4647"}       # dataviz reference palette, slots 1, 2, 3, 8 (validated)
NAME = {"f10d": "Classic", "f11": "Breather", "f13": "Steady", "f14": "Flow"}
INK, INK2, GRID, HUMAN = "#191919", "#666666", "#e6e6e6", "#9a9a9a"


def runs(t):
    t = np.unique(np.asarray(t, float)); br = np.r_[0, np.where(np.diff(t) >= GAP)[0] + 1, len(t)]
    return [(t[a], t[b - 1]) for a, b in zip(br[:-1], br[1:])]


def saw(t):                                                        # seconds stepped without a break, through the song
    x, y = [], []
    for a, b in runs(t):
        x += [a, b, b]; y += [0, b - a, 0]
    return np.array(x), np.array(y)


def notes(sm, lv):
    c = min(chart_json(sm)["charts"], key=lambda c: abs(c["meter"] - lv)); return np.unique([n[0] for n in c["notes"]]), c["meter"]


def strip(ax, t, color, label, xmax, top):
    x, y = saw(t); ax.fill_between(x, y, color=color, alpha=0.25, lw=0); ax.plot(x, y, color=color, lw=1.2)
    ax.set_xlim(0, xmax); ax.set_ylim(0, top); ax.set_yticks([0, 10, 20, 30]); ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    for s in ("left", "bottom"): ax.spines[s].set_color(INK2)
    ax.tick_params(colors=INK2, labelsize=8); longest = max(b - a for a, b in runs(t))
    ax.text(0.005, 0.93, f"{label}   longest {longest:.0f} s, {len(t) / (t[-1] - t[0]):.1f} steps a second", transform=ax.transAxes, fontsize=9, color=INK, va="top")


def main():
    fig = plt.figure(figsize=(13, 13.5)); gs = fig.add_gridspec(3, 1, height_ratios=[1.05, 1.4, 1.1], hspace=0.42)
    # 1. Skye's own ratings: the chart called spam against two rated 5 stars
    sub = gs[0].subgridspec(3, 1, hspace=0.25)
    mine = [("runs/spam/FEEL_flow_L12.sm", 12, "#ec4647", "FEEL., Flow, level 12: your 2 stars, \"way too many notes in quick succession\""),
            ("songs/HUMBLE. (new writer v2)/HUMBLE. (new writer v2).sm", 13, HUMAN, "HUMBLE., level 13 (writer of 11-17): your 5 stars"),
            ("songs/King Kunta (new writer)/King Kunta (new writer).sm", 13, HUMAN, "King Kunta, level 13 (writer of 11-17): your 5 stars")]
    for i, (sm, lv, c, label) in enumerate(mine):
        ax = fig.add_subplot(sub[i]); t, _ = notes(sm, lv); strip(ax, t, c, label, 240, 36)
        if i == 0: ax.set_title("How long you step without a break (seconds), through the song: a break is any gap of 0.3 s or more", loc="left", fontsize=11, color=INK)
        if i < 2: ax.set_xticklabels([])
    ax.set_xticks(range(0, 241, 30)); ax.set_xticklabels([f"{x // 60}:{x % 60:02d}" for x in range(0, 241, 30)])
    # 2. the four writers on the earlier picture's video
    song, lv, a, b = "Mike D Tiny Desk Concert", 13, 0, 480; z = np.load(vm.FEAT / f"{song}.npz"); R, _ = vm.windows(z); k = vm.kinds(R)
    sub = gs[1].subgridspec(4, 1, hspace=0.25); V = pathlib.Path("runs/vid1203")
    for i, w in enumerate(COL):
        ax = fig.add_subplot(sub[i]); t, _ = notes(next((V / w / song).glob("*.sm")), lv); t = t[t < b]
        for kk, x0, x1 in vm.stretches(k, R):
            if kk == "N" and x0 < b: ax.axvspan(x0, min(x1, b), color="#ececec", zorder=0, lw=0)
        strip(ax, t, COL[w], NAME[w], b, 36)
        if i == 0: ax.set_title(f"The same on Mike D, Tiny Desk, level {lv}, first 8 minutes, each writer (light grey: no beat - talk, applause, a break)", loc="left", fontsize=11, color=INK)
        if i < 3: ax.set_xticklabels([])
    ax.set_xticks(range(a, b + 1, 60)); ax.set_xticklabels([f"{x // 60}:{x % 60:02d}" for x in range(a, b + 1, 60)])
    # 3. every video: the longest stretch without a break, each writer; human charts of the same level and tempo as a band
    ax = fig.add_subplot(gs[2]); vids = sorted(p.name for p in (V / "f10d").iterdir() if p.is_dir()); g = np.random.default_rng(0)
    hum = {}
    for s in pickle.load(open("data/index.pkl", "rb")):
        for c in s["charts"]:
            if c["slot"] > 4 or c["n_bpm_changes"] or c["n_stops"] or not (80 <= c["bpm_max"] <= 130) or c["level"] not in (12, 13, 14, 16, 17, 18): continue
            th = np.asarray(c["t"], float)[np.asarray(c["is_step"], bool)]
            if len(th) >= 30: hum.setdefault(13 if c["level"] <= 14 else 17, []).append(max(b - a for a, b in runs(th)))
    foot = []
    for j, lv in enumerate((13, 17)):
        h = np.array(hum[lv]); x0 = j * 5.5
        ax.axhspan(*np.percentile(h, [25, 75]), xmin=(x0 + 0.4) / 11, xmax=(x0 + 4.6) / 11, color="#efefef", zorder=0, lw=0)
        ax.hlines(np.median(h), x0 + 0.4, x0 + 4.6, color=HUMAN, lw=1.5, ls="--", zorder=1)
        ax.text(x0 + 4.6, np.median(h), f" human\n median", fontsize=8, color=INK2, va="center")
        for i, w in enumerate(COL):
            v = np.array([max(b - a for a, b in runs(notes(next((V / w / s).glob("*.sm")), lv)[0])) for s in vids])
            ax.scatter(x0 + 1 + i + g.uniform(-0.18, 0.18, len(v)), v, s=22, color=COL[w], edgecolor="white", lw=0.8, zorder=3)
            ax.hlines(np.median(v), x0 + 1 + i - 0.32, x0 + 1 + i + 0.32, color=INK, lw=2, zorder=4)
        ax.text(x0 + 2.5, 74, f"level {lv}", ha="center", fontsize=10, color=INK, weight="bold"); foot.append(f"level {lv}: {len(h)} charts, levels {'12-14' if lv == 13 else '16-18'}")
    ax.set_xticks([x0 + 1 + i for x0 in (0, 5.5) for i in range(4)]); ax.set_xticklabels([NAME[w] for _ in range(2) for w in COL], fontsize=9, color=INK)
    ax.text(0, -0.13, "Grey band and dashed line: human charts of songs at 80-130 BPM (" + "; ".join(foot) + "), the middle half of them and the middle one. "
            "Human charts here are the games' own songs, not your videos.", transform=ax.transAxes, fontsize=8.5, color=INK2)
    ax.set_xlim(0, 11); ax.set_ylim(0, 78); ax.set_ylabel("longest stretch without a break, s", color=INK2, fontsize=9)
    ax.set_title(f"Your {len(vids)} videos: each writer's longest stretch without a break, one dot per video (black bar: the middle video)", loc="left", fontsize=11, color=INK)
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True); ax.tick_params(colors=INK2, labelsize=8)
    fig.savefig("runs/spam_compare.png", dpi=110, bbox_inches="tight"); print("runs/spam_compare.png")


if __name__ == "__main__":
    main()
