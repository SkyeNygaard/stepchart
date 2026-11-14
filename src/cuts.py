"""Which part of a full song ends up in the DDR cut?

  python src/cuts.py pairs      find songs that exist both as a short cut and as a longer version -> data/cut_pairs.json
  python src/cuts.py align      match every cut against its long version -> data/cut_align.json, and print what was kept
  python src/cuts.py learn      can a model predict what editors keep better than a simple recipe? (no: 67% against 66%)

Matching: both recordings are described 20 times a second by how loud 40 pitch bands are (each band measured against
its own average). Every 5-second piece of the cut is slid along the long version; the best-fitting position says where
in the full song that piece came from. While the cut plays one stretch of the song that position advances in step with
it; where it jumps, the editor made a splice.
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np

RATE, WIN = 20, 100            # description frames per second; frames per piece (5 s)


def describe(path):
    """[frames, 40] at 20 frames/s: band loudness, each band minus its own mean and divided by its own spread."""
    from prep import decode, logmel
    m = logmel(decode(path)).astype(np.float32)
    m = m[: len(m) // 5 * 5].reshape(-1, 5, 40, 2).mean((1, 3))
    return (m - m.mean(0)) / (m.std(0) + 1e-6)


def align(cut, full, top=6, jump=0.25, tol=0.3):
    """For each second of the cut: (time in the cut, matching time in the full song, how well it matches 0..1).
    Repeated music matches in several places, so each piece keeps its few best positions plus "one second on from where
    the previous piece was", and the sequence of positions is chosen as a whole: best total match, with a small price
    (jump) every time the position does not simply advance with the cut."""
    from scipy.signal import correlate
    energy = np.concatenate([[0], np.cumsum((full ** 2).sum(1))])
    norm_full = np.sqrt(energy[WIN:] - energy[:-WIN]) + 1e-6
    cands, prev = [], np.array([], int)
    for a in range(0, len(cut) - WIN + 1, RATE):
        piece = cut[a:a + WIN]
        score = sum(correlate(full[:, b], piece[:, b], mode="valid") for b in range(full.shape[1])) / (norm_full * (np.linalg.norm(piece) + 1e-6))
        left, pos = score.copy(), []
        for _ in range(top):
            k = int(left.argmax()); pos.append(k); left[max(k - RATE, 0):k + RATE] = -1
        pos = np.unique(np.concatenate([pos, prev[prev + RATE < len(score)] + RATE])).astype(int)
        cands.append((a, pos, score[pos])); prev = pos
    best, back = [cands[0][2]], []
    for (a0, p0, _), (a1, p1, s1) in zip(cands[:-1], cands[1:]):
        steady = np.abs((p1[:, None] - a1) - (p0[None, :] - a0)) <= tol * RATE          # [now, before]
        total = best[-1][None, :] - jump * ~steady
        back.append(total.argmax(1)); best.append(s1 + total.max(1))
    k = int(best[-1].argmax()); path = [k]
    for bk in back[::-1]:
        k = int(bk[k]); path.append(k)
    return np.array([(a / RATE, p[k] / RATE, float(sc[k])) for (a, p, sc), k in zip(cands, path[::-1])])


def stretches(al, good=0.45, tol=0.3):
    """Runs of pieces that come from one continuous stretch of the full song: [(cut start, cut end, full start, full end)]."""
    runs, cur = [], None
    for t, f, s in al:
        if cur and abs((f - t) - cur[4]) <= tol:
            cur[1], cur[3] = t + WIN / RATE, f + WIN / RATE; cur[5].append(s)
        else:
            runs.append(cur); cur = [t, t + WIN / RATE, f, f + WIN / RATE, f - t, [s]]
    runs.append(cur)
    runs = [r for r in runs if r and r[1] - r[0] >= 8 and np.mean(r[5]) >= good]
    for r0, r1 in zip(runs[:-1], runs[1:]):                      # two runs overlap by up to one piece in the cut: split the difference
        over = r0[1] - r1[0]
        if over > 0:
            r0[1] -= over / 2; r0[3] -= over / 2; r1[0] += over / 2; r1[2] += over / 2
    return [tuple(float(x) for x in r[:4]) for r in runs]


def demo():
    rng = np.random.default_rng(0); full = rng.normal(size=(3000, 40)).astype(np.float32)          # 150 s of "song"
    cut = np.concatenate([full[200:1000], full[2000:2600]]) + 0.3 * rng.normal(size=(1400, 40)).astype(np.float32)   # 10-50 s, then 100-130 s
    runs = stretches(align(cut, full))
    assert len(runs) == 2 and abs(runs[0][2] - 10) < 0.5 and abs(runs[0][3] - 50) < 5.5 and abs(runs[1][2] - 100) < 5.5 and abs(runs[1][3] - 130) < 0.5, runs
    print("cuts.py self-check passed")


LONG_PACKS = (4874, 2470, 10579)        # packs of long versions of DDR songs (downloaded with src/fetch.py; not training data)
AUDIO = {".mp3", ".ogg", ".wav", ".flac", ".m4a", ".oga", ".opus"}


def loose(title):
    """Title without bracketed additions and without words like "long version", so a cut and its full song compare equal."""
    import re
    t = re.sub(r"[\(\[\{（【～~].*?[\)\]\}）】～~]", " ", (title or "").lower())
    t = re.sub(r"\b(long|full|extended|original|radio|album|single|short|version|ver|mix|edit|cut|size)\b\.?", " ", t)
    return re.sub(r"[\W_]+", "", t)


def seconds(path):
    import subprocess
    try:
        return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout)
    except ValueError:
        return 0.0


def find_pairs(extra_folders=("Music",)):
    """Charted songs (the de-duplicated index) paired with a clearly longer recording of the same title:
    another pack's copy, a long-version pack, or a file in one of the extra folders (the user's own music)."""
    import pickle, re, simfile
    from generate import tags
    un = lambda x: re.sub(r"[\W_]+", "", (x or "").lower())
    longs = {}                                                   # loose title -> [(seconds, artist, audio path, where from)]
    def add(title, artist, secs, audio, src):
        if secs >= 90 and loose(title):
            longs.setdefault(loose(title), []).append((secs, un(artist), str(audio), src))
    for f in pathlib.Path("data/charts").glob("*.json"):
        d = json.load(open(f)); add(d["title"], d["artist"], d["seconds"], d["audio"], f"pack {d['pack']}")
    for pid in LONG_PACKS:
        for folder in pathlib.Path(f"data/raw/{pid}").glob("*/"):
            audio = [a for a in folder.iterdir() if a.suffix.lower() in AUDIO]; chart = [c for c in folder.iterdir() if c.suffix.lower() in (".sm", ".ssc")]
            if audio and chart:
                try:
                    sf = simfile.open(str(chart[0]), strict=False); add(sf.title, sf.artist, seconds(audio[0]), audio[0], f"long-version pack {pid}")
                except Exception:
                    pass
    for root in extra_folders:
        for a in pathlib.Path(root).rglob("*"):
            if a.suffix.lower() in AUDIO:
                t, ar = tags(a); add(t, ar, seconds(a), a, "own music")
    pairs = []
    for s in pickle.load(open("data/index.pkl", "rb")):
        L = s["frames"] / 100
        for secs, artist, audio, src in sorted(longs.get(loose(s["title"]), []), reverse=True):
            a0 = un(s["artist"])
            same_artist = not a0 or not artist or a0 in artist or artist in a0 or "unknown" in artist
            if L >= 60 and secs >= 1.3 * L and secs - L >= 30 and same_artist and audio != s["audio"]:
                pairs.append({"short": s["id"], "short_audio": s["audio"], "long_audio": audio, "short_s": L, "long_s": secs, "title": s["title"], "artist": s["artist"],
                              "family": s["style"], "long_from": src})
                break                                           # one long version per charted song: the longest
    return pairs


def bars(path, dev="cpu"):
    """A song as bars: (start time of every bar [n+1], features [n, 9], unit vectors of how each bar sounds [n, k]).
    Features per bar: seconds from the start, seconds to the end, position 0..1, loudness and busyness against the
    song's own average, how many other bars sound alike, the same for bars later in the song, how different it sounds
    from the bar before (a new section starts where this is high), bar length."""
    from prep import decode, logmel
    from beats import track
    from arrows import step_audio
    from chart import onset_strength
    mel = logmel(decode(path)).astype(np.float32); T = len(mel)
    _, beats, downs = track(decode(path, 22050), device=dev)
    beats = np.asarray(beats); per = float(np.median(np.diff(beats))) if len(beats) > 4 else 0.5
    first = int(np.argmin(np.abs(beats - downs[0]))) % 4 if len(downs) and len(beats) else 0
    edges = beats[first::4] if len(beats) > 8 else np.arange(0, T / 100, 4 * per)
    edges = np.concatenate([np.arange(edges[0] - 4 * per, 0, -4 * per)[::-1], edges, np.arange(edges[-1] + 4 * per, T / 100, 4 * per)])
    edges = edges[(edges >= 0) & (edges < T / 100 - 1)]
    n = len(edges) - 1
    sixteenths = np.concatenate([np.linspace(edges[i], edges[i + 1], 16, endpoint=False) for i in range(n)])
    a = step_audio(mel, np.clip(np.round(sixteenths * 100).astype(int), 0, T - 1)); a = (a - a.mean(0)) / (a.std(0) + 1e-6)
    v = a.reshape(n, -1); v = v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9); sim = v @ v.T; np.fill_diagonal(sim, 0)
    lvl = mel.mean(1); on = onset_strength(mel); fr = np.clip(np.round(edges * 100).astype(int), 0, T - 1)
    mean = lambda x: np.array([x[fr[i]:max(fr[i + 1], fr[i] + 1)].mean() for i in range(n)])
    z = lambda x: (x - x.mean()) / (x.std() + 1e-6)
    later = np.triu(sim >= 0.6, 1).sum(1)
    X = np.stack([edges[:-1], T / 100 - edges[:-1], edges[:-1] / (T / 100), z(mean(lvl)), z(mean(on[:T])), (sim >= 0.6).sum(1), later,
                  1 - np.concatenate([[0], np.sum(v[1:] * v[:-1], 1)]), np.diff(edges)], 1)
    return edges, X.astype(np.float32), v


def best_cut(edges, gain, v, length, max_start=20.0, smooth=0.5):
    """Choose what to keep: an opening piece [s, a) and optionally a later piece [b, e), in whole bars, about `length`
    seconds in all. gain [bars]: how much each bar is worth keeping (can be negative). The opening piece may start up
    to max_start seconds in. A splice is rewarded (smooth) when the bar before it sounds like the bar before the place
    the music resumes, so that the join is not heard. Returns [(start s, end s), ...]."""
    n = len(gain); P = np.concatenate([[0], np.cumsum(gain)]); dur = np.diff(edges); D = np.concatenate([[0], np.cumsum(dur)])
    best, out = -1e9, None
    for s_ in np.flatnonzero(edges[:-1] <= max_start):
        e1 = int(np.searchsorted(D, D[s_] + length))                         # one piece
        if e1 <= n and P[e1] - P[s_] > best:
            best, out = P[e1] - P[s_], [(s_, e1)]
        for a in range(s_ + 4, n - 4):
            head = D[a] - D[s_]
            if head >= length - 8:
                break
            for e in (n,) + tuple(range(n - 1, max(n - 12, a + 8), -1)):  # the second piece ends at the song's end or a few bars before it
                b = int(np.searchsorted(D, D[e] - (length - head)))
                if b <= a + 1 or e - b < 4:
                    continue
                val = P[a] - P[s_] + P[e] - P[b] + smooth * float(v[a - 1] @ v[b - 1]) + 0.3 * (e == n)   # 70% of human cuts run to the song's real ending
                if val > best:
                    best, out = val, [(s_, a), (b, e)]
    return [(float(edges[i]), float(edges[j])) for i, j in out] if out else [(0.0, float(min(length, edges[-1])))]


def crop(path, length=107.0, dev="cpu"):
    """Cut a full song down to about `length` seconds the way DDR cuts are made (README, "Which part of a song is
    charted"): the opening, then the ending, joined on bar lines where the music matches. 107 s is the median length of
    an official arcade cut. Returns (stereo sound at 44.1 kHz [samples, 2], [(start s, end s), ...] kept from the
    original). A learned chooser was tried and was no better than this recipe (67% against 66% agreement with 50 human
    cuts), so there is no model here."""
    import subprocess
    edges, X, v = bars(path, dev)
    gain = np.where(np.arange(len(X)) < 0.75 * length / np.diff(edges).mean(), 0.2, 0.0)      # the opening is what editors keep most
    kept = best_cut(edges, gain, v, length)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "2", "-ar", "44100", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    pcm = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2); sr = 44100
    if len(kept) == 2:                                           # line the two sides of the join up exactly: slide the second
        (s0, a), (b, e) = kept                                   # piece by up to 50 ms until the second before it matches
        env = lambda x: np.convolve(np.abs(x).mean(1), np.ones(220) / 220, "same")[::44]      # loudness outline, 1000 points/s
        A = env(pcm[int((a - 1.0) * sr):int(a * sr)]); Bw = env(pcm[max(int((b - 1.05) * sr), 0):int((b + 0.05) * sr)])
        if len(A) > 500 and len(Bw) >= len(A) + 90:
            score = [float(np.corrcoef(A, Bw[k:k + len(A)])[0, 1]) for k in range(0, 100)]
            if max(score) > 0.5:
                b += (int(np.argmax(score)) - 50) / 1000
        kept = [(s0, a), (b, e)]
    parts = [pcm[int(x * sr):int(y * sr)].copy() for x, y in kept]
    for i in range(1, len(parts)):                               # 20 ms cross-fade at each join, so there is no click
        n = 882; ramp = np.linspace(0, 1, n, dtype=np.float32)[:, None]
        parts[i - 1][-n:] = parts[i - 1][-n:] * (1 - ramp) + parts[i][:n] * ramp; parts[i] = parts[i][n:]
    out = np.concatenate(parts)
    if kept[-1][1] < len(pcm) / sr - 4:                          # the last piece stops before the song does: fade out over 3 s
        n = min(3 * sr, len(out)); out[-n:] *= np.linspace(1, 0, n, dtype=np.float32)[:, None]
    return out, kept


if __name__ == "__main__":
    demo()
    if sys.argv[1] == "learn":
        import pickle
        from sklearn.ensemble import HistGradientBoostingClassifier
        R = [r for r in json.load(open("data/cut_align.json")) if len(r["runs"]) <= 4]
        cache = pathlib.Path("data/cut_bars.pkl"); B = pickle.load(open(cache, "rb")) if cache.exists() else {}
        for r in R:
            if r["long_audio"] not in B:
                B[r["long_audio"]] = bars(r["long_audio"], sys.argv[2] if len(sys.argv) > 2 else "cpu")
        pickle.dump(B, open(cache, "wb"))
        overlap = lambda a, b: sum(max(0, min(x[1], y[1]) - max(x[0], y[0])) for x in a for y in b)
        human = lambda r: [(x[2], x[3]) for x in r["runs"]]; total = lambda segs: sum(e - s for s, e in segs)
        def labels(r):
            edges = B[r["long_audio"]][0]
            return np.array([overlap([(edges[i], edges[i + 1])], human(r)) >= 0.5 * (edges[i + 1] - edges[i]) for i in range(len(edges) - 1)])
        res = {}
        for k, r in enumerate(R):
            edges, X, v = B[r["long_audio"]]; L = total(human(r))
            train = [q for q in R if q["long_audio"] != r["long_audio"]]
            m = HistGradientBoostingClassifier(max_iter=120, learning_rate=0.06, max_leaf_nodes=8, min_samples_leaf=20, l2_regularization=1.0, random_state=0)
            m.fit(np.concatenate([B[q["long_audio"]][1] for q in train]), np.concatenate([labels(q) for q in train]))
            prob = m.predict_proba(X)[:, 1]
            rate = float(np.mean(np.concatenate([labels(q) for q in train])))
            for name, segs in (("opening 80% + ending 20%, no bar lines", [(0, 0.8 * L), (r["long_s"] - 0.2 * L, r["long_s"])]),
                               ("recipe on bar lines, joins where the music matches", best_cut(edges, np.where(np.arange(len(X)) < 0.75 * L / np.diff(edges).mean(), 0.2, 0.0) - 0.0, v, L)),
                               ("model's choice", best_cut(edges, (prob - rate) * np.diff(edges), v, L, smooth=0.5))):
                res.setdefault(name, []).append((overlap(segs, human(r)) / L, total(segs) / L))
        print(f"{len(R)} human cuts; share of the human cut's material kept (model fitted without the song being tested):")
        for name, vals in res.items():
            a = np.array(vals); print(f"  {name:52s} mean {a[:, 0].mean():.0%}   median {np.median(a[:, 0]):.0%}   worst quarter below {np.quantile(a[:, 0], 0.25):.0%}   (length x{a[:, 1].mean():.2f})")
    if sys.argv[1] == "pairs":
        pairs = find_pairs(); json.dump(pairs, open("data/cut_pairs.json", "w"), indent=1)
        import collections
        print(len(pairs), "candidate pairs;", dict(collections.Counter(p["long_from"].split(" ")[0] + (" pack" if "pack" in p["long_from"] else " music") for p in pairs)),
              "| cut from:", dict(collections.Counter(p["family"] for p in pairs)))
    if sys.argv[1] == "align":
        pairs = json.load(open("data/cut_pairs.json")); res = []
        for p in pairs:
            try:
                cut, full = describe(p["short_audio"]), describe(p["long_audio"])
            except Exception as e:
                print("FAILED", p["title"], repr(e)[:100]); continue
            al = align(cut, full); runs = stretches(al)
            kept = sum(r[1] - r[0] for r in runs)
            res.append(dict(p, runs=runs, match=float(np.median(al[:, 2])), explained=kept / (len(cut) / RATE)))
            if res[-1]["match"] < 0.6 or res[-1]["explained"] < 0.7:   # another recording (a cover, a remix): not a cut of this song
                res.pop(); print(f"{p['title'][:26]:26s} not the same recording (match {np.median(al[:, 2]):.2f})", flush=True); continue
            fmt = lambda x: f"{int(x // 60)}:{int(x % 60):02d}"
            print(f"{p['title'][:26]:26s} cut {fmt(p['short_s'])} of {fmt(p['long_s'])} | match {res[-1]['match']:.2f}, {res[-1]['explained']:4.0%} of the cut located | "
                  + ("  +  ".join(f"{fmt(r[2])}-{fmt(r[3])}" for r in runs) or "no stretch found"), flush=True)
        json.dump(res, open("data/cut_align.json", "w"), indent=1)
