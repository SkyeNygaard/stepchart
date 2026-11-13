"""What do human charts step to - drums, bass, vocals, or the rest - and what do the steps v3 misses sit on?

  python src/stems_study.py

Uses the Demucs separation of the validation songs (python src/hear.py stems mps val). For every 10 ms frame and every
stem we know how fast that stem is getting louder. A stem "has an onset" at a step if, within 20 ms of the step, that
curve is more than one standard deviation above the stem's own average for the song.

Reported for pop songs and for official DDR songs separately:
  - of all human steps, the share with an onset in each stem, and the share with a vocal onset but no drum onset
  - the same for the steps v3 writes (level mode, one threshold per difficulty)
  - the same for human steps v3 missed, and for v3 steps no human wrote
  - as a yardstick, the same for random beat-grid positions
If humans often step on vocal-only moments and v3 mostly misses those, then v3 is deaf to something that matters.
"""
import json, pathlib, pickle, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np
from place import onset_frames, peaks
from packs import POP_PACKS

STEMS = ["drums", "bass", "other", "vocals"]


def onset_flags(x):
    """[frames, 4] True where that stem has an onset within 20 ms."""
    r = np.stack([x[:, k * 22 + 21].astype(np.float32) for k in range(4)], 1)
    z = (r - r.mean(0)) / (r.std(0) + 1e-6)
    near = np.maximum.reduce([np.roll(z, d, 0) for d in (-2, -1, 0, 1, 2)])
    return near > 1.0


def describe(flags, frames):
    f = flags[np.clip(frames, 0, len(flags) - 1)]
    if not len(f):
        return None
    d, b, o, v = f.T
    return np.array([d.mean(), b.mean(), o.mean(), v.mean(), (v & ~d).mean(), (~d & ~b & ~o & ~v).mean()])


def song_report(folder, dev="mps"):
    """The same question for a generated song folder: per level, what do the written steps sit on?"""
    import hear
    from preview import chart_json
    folder = pathlib.Path(folder)
    flags = onset_flags(hear.stems({"audio": str(next(folder.glob("*.ogg")))}, dev))
    d = chart_json(next(folder.glob("*.sm")))
    print(f"{d['title']} ({d['bpm']}): share of written steps with an onset in each stem")
    print(f"  {'level':>5s} {'steps':>6s} {'drums':>6s} {'bass':>6s} {'other':>6s} {'vocals':>6s} {'vocal only':>10s} {'nothing':>8s}")
    for c in d["charts"]:
        fr = np.unique(np.round(np.array([n[0] for n in c["notes"]]) * 100).astype(int))
        m = describe(flags, fr)
        print(f"  {c['meter']:5d} {len(fr):6d} {m[0]:6.2f} {m[1]:6.2f} {m[2]:6.2f} {m[3]:6.2f} {m[4]:10.2f} {m[5]:8.2f}")
    beats = np.round(np.array([b[0] for b in d["beats"]]) * 100).astype(int)
    half = np.unique(np.concatenate([beats, (beats[:-1] + beats[1:]) // 2]))
    sixteenth = np.unique(np.concatenate([half, (half[:-1] + half[1:]) // 2]))
    for name, fr in (("every beat and half-beat", half), ("every 16th-note position", sixteenth)):
        m = describe(flags, fr)
        print(f"  {name:>24s}: drums {m[0]:.2f}  bass {m[1]:.2f}  other {m[2]:.2f}  vocals {m[3]:.2f}  vocal only {m[4]:.2f}  nothing {m[5]:.2f}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        for f in sys.argv[1:]:
            song_report(f)
        sys.exit()
    S = {s["id"]: s for s in pickle.load(open("data/index.pkl", "rb"))}
    P = pickle.load(open("runs/v3/probs_level.pkl", "rb"))
    bench = json.load(open("runs/v3/bench_level.json"))
    thr = {int(k): v for k, v in bench["thresholds"].items()}
    rows = {}
    for k, p in P.items():
        f = pathlib.Path(f"data/hear/stems/{k[1]}.npy")
        s = S.get(k[1])
        if k[0] != "val" or k[2] > 4 or s is None or not f.exists() or s.get("q", 1) <= 0:
            continue
        flags = onset_flags(np.load(f))
        ref = onset_frames(s, next(c for c in s["charts"] if c["slot"] == k[2]))
        est = peaks(p.astype(np.float32), thr[k[2]])[0]
        hit_h = np.array([np.abs(est - r).min() <= 2 for r in ref]) if len(est) else np.zeros(len(ref), bool)
        hit_e = np.array([np.abs(ref - e).min() <= 2 for e in est]) if len(ref) else np.zeros(len(est), bool)
        b = np.load(f"data/beats/{k[1]}.npz")["beats"]
        grid = np.round(np.interp(np.arange(0, len(b) - 1, 0.5), np.arange(len(b)), b) * 100).astype(int)     # beats and half-beats
        grid = grid[(grid > ref.min()) & (grid < ref.max())] if len(ref) else grid
        group = ("pop, fan-made" if not s.get("gold") else "pop, official") if s["pack"] in POP_PACKS else ("official DDR / ITG" if s.get("gold") else "other fan-made")
        for name, fr in (("human steps", ref), ("v3 steps", est), ("human steps v3 missed", ref[~hit_h]), ("v3 steps no human wrote", est[~hit_e]), ("random beat positions", grid)):
            d = describe(flags, fr)
            if d is not None:
                rows.setdefault((group, k[2] >= 3, name), []).append((d, len(fr)))
    print("share of steps with an onset in each stem (within 20 ms); 'vocal only' = vocal onset without a drum onset; 'nothing' = no stem has an onset")
    for group in ("official DDR / ITG", "pop, official", "pop, fan-made", "other fan-made"):
        for hard in (False, True):
            if not any(g == group and h == hard for g, h, _ in rows):
                continue
            n_charts = len(rows.get((group, hard, "human steps"), []))
            print(f"\n{group} - {'Hard and Challenge' if hard else 'Beginner to Medium'} ({n_charts} charts)")
            print(f"  {'':26s} {'drums':>6s} {'bass':>6s} {'other':>6s} {'vocals':>6s} {'vocal only':>10s} {'nothing':>8s}")
            for name in ("human steps", "v3 steps", "human steps v3 missed", "v3 steps no human wrote", "random beat positions"):
                r = rows.get((group, hard, name))
                if r:
                    m = np.average([x[0] for x in r], axis=0, weights=[x[1] for x in r])
                    print(f"  {name:26s} {m[0]:6.2f} {m[1]:6.2f} {m[2]:6.2f} {m[3]:6.2f} {m[4]:10.2f} {m[5]:8.2f}")
