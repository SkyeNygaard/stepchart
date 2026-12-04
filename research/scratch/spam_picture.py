"""12-04: a picture of "spam". Skye, after FEEL. on Flow at level 12: "Way too many notes in quick succession"; then
"Spam is how many steps in like 0.5 seconds". The measure: per step, how many steps start in the half second from it (a
jump counts once); a burst is 5 or more (10+ steps a second, briefly), overlapping half seconds merged into one burst.
Steps a second over 5 s averages a burst with the calm around it; this does not.
  python research/scratch/spam_picture.py      -> runs/spam_compare.png (reads only stored charts; no network runs)"""
import sys, pathlib, pickle, numpy as np
sys.path[:0] = ["src", "research/scratch"]
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from preview import chart_json
import video_marks as vm

WIN, K = 0.5, 5
COL = {"f10d": "#257de0", "f11": "#f47230", "f13": "#00b894", "f14": "#ec4647"}       # dataviz reference palette, slots 1, 2, 3, 8 (validated)
NAME = {"f10d": "Classic", "f11": "Breather", "f13": "Steady", "f14": "Flow"}
INK, INK2, GRID, HUMAN = "#191919", "#666666", "#e6e6e6", "#9a9a9a"


def per_half(t):                                                   # per step: steps starting in the half second from it
    t = np.unique(np.asarray(t, float)); return t, np.searchsorted(t, t + WIN - 1e-6) - np.arange(len(t))


def bursts_per_min(t):
    t, n = per_half(t); out = []
    for i in np.where(n >= K)[0]:
        a, b = t[i], t[i + n[i] - 1]
        if out and a <= out[-1][1]: out[-1][1] = max(out[-1][1], b)
        else: out.append([a, b])
    return 60 * len(out) / max(t[-1] - t[0], 1)


def notes(sm, lv):
    c = min(chart_json(sm)["charts"], key=lambda c: abs(c["meter"] - lv)); return np.unique([n[0] for n in c["notes"]])


def strip(ax, t, color, label, xmax):
    t, n = per_half(t); edges = np.arange(0, xmax + 5, 5); y = np.zeros(len(edges) - 1)
    for i, k in zip(np.minimum(np.searchsorted(edges, t, "right") - 1, len(y) - 1), n): y[i] = max(y[i], k)   # the busiest half second in each 5 s
    ax.axhspan(K - 0.5, 9.5, color="#f7f7f7", zorder=0, lw=0)
    ax.step(edges[:-1], y, where="post", color=color, lw=1.4); ax.fill_between(edges[:-1], y, step="post", color=color, alpha=0.2, lw=0)
    ax.set_xlim(0, xmax); ax.set_ylim(0, 9.5); ax.set_yticks([0, 2, 4, 6, 8]); ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    for s in ("left", "bottom"): ax.spines[s].set_color(INK2)
    ax.tick_params(colors=INK2, labelsize=8)
    ax.text(0.005, 0.97, f"{label}   {bursts_per_min(t):.1f} bursts a minute, {len(t) / (t[-1] - t[0]):.1f} steps a second", transform=ax.transAxes, fontsize=9, color=INK, va="top")


def mmss(ax, a, b, every):
    ax.set_xticks(range(a, b + 1, every)); ax.set_xticklabels([f"{x // 60}:{x % 60:02d}" for x in range(a, b + 1, every)])


def main():
    fig = plt.figure(figsize=(13, 13.5)); gs = fig.add_gridspec(3, 1, height_ratios=[1.05, 1.4, 1.1], hspace=0.42)
    # 1. Skye's own ratings: the chart called spam against two rated 5 stars
    sub = gs[0].subgridspec(3, 1, hspace=0.25)
    mine = [("runs/spam/FEEL_flow_L12.sm", 12, "#ec4647", "FEEL., Flow, level 12: your 2 stars, \"way too many notes in quick succession\""),
            ("songs/HUMBLE. (new writer v2)/HUMBLE. (new writer v2).sm", 13, HUMAN, "HUMBLE., level 13 (writer of 11-17): your 5 stars"),
            ("songs/King Kunta (new writer)/King Kunta (new writer).sm", 13, HUMAN, "King Kunta, level 13 (writer of 11-17): your 5 stars")]
    for i, (sm, lv, c, label) in enumerate(mine):
        ax = fig.add_subplot(sub[i]); strip(ax, notes(sm, lv), c, label, 240)
        if i == 0: ax.set_title("The most steps inside any half second, in each 5 seconds of the song (shaded: 5 or more, a burst)", loc="left", fontsize=11, color=INK)
        if i < 2: ax.set_xticklabels([])
    mmss(ax, 0, 240, 30)
    # 2. the four writers on the earlier picture's video
    song, lv, a, b = "Mike D Tiny Desk Concert", 13, 0, 480; z = np.load(vm.FEAT / f"{song}.npz"); R, _ = vm.windows(z); k = vm.kinds(R)
    sub = gs[1].subgridspec(4, 1, hspace=0.25); V = pathlib.Path("runs/vid1203")
    for i, w in enumerate(COL):
        ax = fig.add_subplot(sub[i]); t = notes(next((V / w / song).glob("*.sm")), lv); t = t[t < b]
        for kk, x0, x1 in vm.stretches(k, R):
            if kk == "N" and x0 < b: ax.axvspan(x0, min(x1, b), color="#e4e4e4", zorder=0, lw=0)
        strip(ax, t, COL[w], NAME[w], b)
        if i == 0: ax.set_title(f"The same on Mike D, Tiny Desk, level {lv}, first 8 minutes, each writer (darker grey: no beat - talk, applause, a break)", loc="left", fontsize=11, color=INK)
        if i < 3: ax.set_xticklabels([])
    mmss(ax, a, b, 60)
    # 3. every video: bursts a minute by writer, against human charts of songs at a similar tempo
    ax = fig.add_subplot(gs[2]); vids = sorted(p.name for p in (V / "f10d").iterdir() if p.is_dir()); g = np.random.default_rng(0); hum = {}
    for s in pickle.load(open("data/index.pkl", "rb")):
        for c in s["charts"]:
            if c["slot"] > 4 or c["n_bpm_changes"] or c["n_stops"] or not (80 <= c["bpm_max"] < 130) or c["level"] not in (12, 13): continue
            th = np.asarray(c["t"], float)[np.asarray(c["is_step"], bool)]
            if len(np.unique(th)) >= 30: hum.setdefault(c["level"], []).append(bursts_per_min(th))
    feel = bursts_per_min(notes("runs/spam/FEEL_flow_L12.sm", 12))
    for j, lv in enumerate((12, 13)):
        x0 = j * 6.5
        for i, w in enumerate(COL):
            v = np.array([bursts_per_min(notes(next((V / w / s).glob("*.sm")), lv)) for s in vids])
            ax.scatter(x0 + 1 + i + g.uniform(-0.18, 0.18, len(v)), v, s=22, color=COL[w], edgecolor="white", lw=0.8, zorder=3)
            ax.hlines(v.mean(), x0 + 1 + i - 0.32, x0 + 1 + i + 0.32, color=INK, lw=2, zorder=4)
        h = np.array(hum[lv]); ax.scatter(x0 + 5.2 + g.uniform(-0.3, 0.3, len(h)), h, s=8, color=HUMAN, lw=0, alpha=0.6, zorder=2)
        ax.hlines(h.mean(), x0 + 5.2 - 0.42, x0 + 5.2 + 0.42, color=INK, lw=2, zorder=4)
        ax.text(x0 + 3.1, 21.5, f"level {lv}", ha="center", fontsize=10, color=INK, weight="bold")
        if lv == 12: ax.scatter([x0 + 4], [feel], s=90, marker="*", color="#ec4647", edgecolor=INK, lw=0.8, zorder=5); ax.annotate("your FEEL.", (x0 + 4, feel), (x0 + 4.25, feel + 2.2), fontsize=8, color=INK, arrowprops=dict(arrowstyle="-", color=INK2, lw=0.6))
    ax.set_xticks([x0 + p for x0 in (0, 6.5) for p in (1, 2, 3, 4, 5.2)]); ax.set_xticklabels([n for _ in range(2) for n in [NAME[w] for w in COL] + ["Human"]], fontsize=9, color=INK)
    ax.set_xlim(0.3, 12.5); ax.set_ylim(-0.5, 23); ax.set_ylabel("bursts a minute", color=INK2, fontsize=9)
    ax.set_title(f"Your {len(vids)} videos: bursts a minute (5+ steps inside half a second), one dot per video; black bar: the average", loc="left", fontsize=11, color=INK)
    ax.text(0, -0.13, f"Human: charts from the training data of songs at 80-130 BPM ({len(hum[12])} at level 12, {len(hum[13])} at level 13), one dot each - other songs than your videos, as no human charts of your videos exist.",
            transform=ax.transAxes, fontsize=8.5, color=INK2)
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True); ax.tick_params(colors=INK2, labelsize=8)
    fig.savefig("runs/spam_compare.png", dpi=110, bbox_inches="tight"); print("runs/spam_compare.png")


if __name__ == "__main__":
    main()
