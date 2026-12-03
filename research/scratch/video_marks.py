"""11-20 (NOTEBOOK "A test set from Skye's own videos"): Skye's videos in DDRVideos/ -> per video, what the beat finder
(small0) and the loudness curve say per 10 s, candidate stretches without music, and (with "charts") what today's site
settings write there. Kept per video in runs/videos/_feat/<name>.npz; charts in runs/videos/<name>/.
  python research/scratch/video_marks.py            the strips and the candidate stretches
  python research/scratch/video_marks.py charts     first write every video with runs/meta.json (all levels), then the same with steps"""
import sys, os, re, json, pathlib, numpy as np, torch
sys.path[:0] = ["src", "research/scratch"]
from prep import decode, logmel
from beats import track_steps
from nets import drive, torch_runner
from generate import intensity, audible
import chart
SRC, OUT = pathlib.Path("DDRVideos"), pathlib.Path(os.environ.get("VIDEO_OUT", "runs/videos")); FEAT = pathlib.Path("runs/videos/_feat"); FEAT.mkdir(parents=True, exist_ok=True)
META = os.environ.get("VIDEO_META", "runs/meta.json")              # VIDEO_OUT, VIDEO_META (11-20): another writer's charts of the same videos, beside today's
W = 10                                                             # seconds a window


def name_of(f):
    n = re.sub(r"^YTDown\.com_YouTube_Media_[A-Za-z0-9_-]{11}_", "", f.stem); n = re.sub(r"_\d{3}_\d+[pk]( \(1\))?$", "", n)
    n = re.sub(r"-(Official|official)-.*$|-SnapYT\.App$|-trippy-fairy-edit$", "", n)
    return n.replace("-", " ").strip()


def videos():
    seen = {}
    for f in sorted(SRC.iterdir()):
        if f.suffix.lower() in (".mp4", ".mp3", ".m4a", ".webm", ".mkv", ".mov") and name_of(f) not in seen: seen[name_of(f)] = f
    return seen


def feat(name, f):
    p = FEAT / (name + ".npz")
    if not p.exists():
        mel = np.asarray(logmel(decode(f)), np.float32)
        logits, beats, downs = drive(track_steps(decode(f, 22050)), feat.run)
        grid, info = chart.tempo_map(beats, downs, onset=chart.onset_strength(mel))
        gb = np.asarray(grid.time_at(np.arange(0, int(np.floor(float(grid.beat_at(len(mel) / 100.0)))) + 1, 0.5)), float)     # the grid's beats and half beats
        np.savez(p, p=(1 / (1 + np.exp(-logits[:, 0]))).astype(np.float32), beats=beats, arc=intensity(mel), ev=audible(mel), grid=gb, bpm=float(info.get("bpm", 0) or 0), steady=bool(info.get("steady", True)))
    return np.load(p)
feat.run = None


def windows(z):
    T = len(z["arc"]) / 100.0; per = float(np.median(np.diff(z["beats"]))) if len(z["beats"]) > 3 else 0.5; rows = []
    for a in range(0, int(T), W):
        b = z["beats"][(z["beats"] >= a) & (z["beats"] < a + W)]; seg = z["p"][a * 50:(a + W) * 50]
        sure = float(np.sort(seg)[-max(len(seg) // 25, 1):].mean()) if len(seg) else 0.0
        off = float(np.mean(np.abs(b[:, None] - z["grid"][None]).min(1) > 0.035)) if len(b) and len(z["grid"]) else np.nan
        rows.append((a, len(b) / (min(W, T - a) / per), sure, float(z["arc"][a * 100:(a + W) * 100].mean()), off))
    return np.array(rows), per


def kinds(R):
    """Per window: 'N' no beat (the beat finder is unsure AND marks under 70% of the beats), 'q' quiet with a beat (loudness
    near the floor, beat present), '.' music. Cut-offs chosen by eye from three library tracks (NOTEBOOK 11-20): a first
    guess for Skye to correct, not a rule."""
    return np.where((R[:, 2] < 0.85) & (R[:, 1] < 0.7), "N", np.where(R[:, 3] <= -0.8, "q", "."))


def stretches(k, R):
    out, i = [], 0
    while i < len(k):
        j = i
        while j < len(k) and k[j] == k[i]: j += 1
        if k[i] != ".": out.append((k[i], int(R[i, 0]), int(R[j - 1, 0]) + W))
        i = j
    return out


mmss = lambda s: f"{int(s) // 60}:{int(s) % 60:02d}"
if __name__ == "__main__":
    V = videos(); feat.run = torch_runner(torch.device("cpu"), beats="small0"); charts = "charts" in sys.argv[1:]
    if charts:
        from generate import make, load_arrows
        meta = json.load(open(META)); dev = torch.device("mps"); arrow = load_arrows(meta["arrows"], dev)
        for name, f in V.items():
            if not list((OUT / name).glob("*.sm")) if (OUT / name).exists() else True:
                make(f, title=name, out=str(OUT), meta=meta, arrow=arrow, dev=dev, seed=int(os.environ.get("VIDEO_SEED", 0))); print("written", name, flush=True)   # VIDEO_SEED (12-03): another draw by the same writer
        from preview import chart_json
    marks = {}; tot = {"N": [], "q": []}; rest = []
    for name, f in V.items():
        z = feat(name, f); R, per = windows(z); k = kinds(R); st = stretches(k, R); marks[name] = [(a, b, kind) for kind, a, b in st]
        beat = "".join("#" if s >= 0.9 and n >= 0.8 else "." if (s < 0.85 and n < 0.7) else "+" for _, n, s, _, _ in R)
        loud = "".join("_" if l <= -0.8 else "-" if l < -0.3 else "=" if l < 0.4 else "^" for *_, l, _ in R)
        offg = "".join(" " if np.isnan(o) else "x" if o > 0.5 else "~" if o > 0.2 else " " for *_, o in R)
        print(f"== {name}  ({mmss(len(z['arc']) / 100)}, about {60 / per:.0f} beats a minute{'' if z['steady'] else ', tempo wanders'})")
        print(f"   beat   {beat}\n   loud   {loud}\n   offgrid{' ' if offg.strip() else ''}{offg}" if offg.strip() else f"   beat   {beat}\n   loud   {loud}")
        if charts:
            sm = next((OUT / name).glob("*.sm")); ch = chart_json(sm)["charts"]
            for lv in (9, 13):
                c = min(ch, key=lambda c: abs(c["meter"] - lv)); t = np.unique(np.array([n[0] for n in c["notes"]], float)); pace = len(t) / max(t[-1] - t[0], 1.0)
                d = np.array([((t >= a) & (t < a + W)).sum() / W for a in R[:, 0]]) / pace
                print(f"   lvl {c['meter']:2d} " + "".join(" " if x == 0 else "." if x < 0.25 else ":" if x < 0.6 else "*" for x in d) + f"   {len(t)} steps, {pace:.2f} a second")
                if lv == 13:
                    inside = np.zeros(len(t), bool); T = len(z["arc"]) / 100; nq = int(T // 5); loud = np.array([z["arc"][k * 500:(k + 1) * 500].mean() for k in range(nq)]); qf = np.argsort(loud)[:max(nq // 5, 1)]
                    for kind, a, b in st: inside |= (t >= a) & (t < b); tot[kind].append(100 * ((t >= a) & (t < b)).sum() / (b - a) / pace)
                    rest.append((int((~inside).sum()), (np.searchsorted(t, t + 2.0, "left") - np.arange(len(t))).max() / 2.0, np.mean([((t >= 5 * k) & (t < 5 * k + 5)).sum() / 5 for k in qf]) / pace, pace))
                for kind, a, b in st:
                    n = ((t >= a) & (t < b)).sum(); print(f"      {'no beat' if kind == 'N' else 'quiet, with a beat':18s} {mmss(a)}-{mmss(b)}: {n:3d} steps at level {c['meter']} = {100 * n / (b - a) / pace:3.0f}% of the chart's pace")
        elif st:
            print("   candidates: " + "; ".join(f"{'no beat' if kind == 'N' else 'quiet with a beat'} {mmss(a)}-{mmss(b)}" for kind, a, b in st))
    if charts:
        R = np.array(rest); print(f"SUMMARY {META}, level 13, {len(R)} videos:")
        for kind, name in (("N", "no beat"), ("q", "quiet, with a beat")):
            v = np.array(tot[kind]); print(f"  {name:18s} {len(v)} candidates: median {np.median(v):.0f}% of the chart's pace | under 15%: {(v < 15).sum()} | 15-50%: {((v >= 15) & (v < 50)).sum()} | 50% and over: {(v >= 50).sum()}")
        print(f"  steps outside every candidate: {int(R[:, 0].sum())} | busiest 2 s, median {np.median(R[:, 1]):.2f} a second | quiet-fifth share, median {100 * np.median(R[:, 2]):.0f}% | pace, median {np.median(R[:, 3]):.2f} a second")
    json.dump(marks, open(OUT / "candidates.json", "w"), indent=1)
