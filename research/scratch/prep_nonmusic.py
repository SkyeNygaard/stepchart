"""Sound that is not music, for the writer's made training examples (NOTEBOOK 11-20, "f11"; Skye chose "teach it with made
examples"). From two downloaded sets - LibriSpeech dev-clean (read speech, 16 kHz; openslr.org/12, CC BY 4.0) and ESC-50
(2,000 five-second everyday sounds; github.com/karolpiczak/ESC-50, CC BY-NC) - "scenes" of 75 s are mixed as waveforms:
  talk over a place   speech of one reader with pauses, over one to three kinds of everyday sound
  talk                speech over a faint hiss
  a place             everyday sounds only
  near silence        nothing, or a faint hiss, sometimes with one sound in it
each at a loudness drawn between "as loud as the music" and about 28 dB under it (near silence: far lower), measured as
the store measures sound: the mean of the 40-band bytes against the median of the training songs' half bars. Then the
same spectrogram and bytes as the songs' (prep.logmel, 40 bands, 8 bits).
  data/nonmusic/stream.npy [frames, 40] uint8, 100 frames a second; scenes.npy [scenes, 2] = first frame, frames;
  scenes.json (what each scene is); examples/*.ogg (six scenes to listen to)
fill.py with_insert cuts a made stretch out of one scene at the song's tempo. ESC-50's "clock_tick" is left out (a steady
tick without music). Skye's own videos are never used here: they are the test.
  python research/scratch/prep_nonmusic.py [scenes=120]
  python research/scratch/prep_nonmusic.py beats     stream_beats.npy [frames at 50 a second, 2] uint8: the beat finder on each scene (f13)
  python research/scratch/prep_nonmusic.py noise [scenes=40]   f15 (12-04): steady loud noise, made here from random numbers
      (no download): hiss (white to pink), rumble, swells (wind- or sea-like), crowd (dense random crackle, as applause or
      rain), each between about 3 dB louder than the music's median and 15 dB under it -> noise_stream.npy, noise_scenes.npy,
      noise_beats.npy, noise_scenes.json, examples/noise *.ogg. The 11-20 scenes were mostly quieter than music, and Flow
      stepped through loud hiss (NOTEBOOK 12-04)."""
import sys, csv, json, pathlib, subprocess, numpy as np
from multiprocessing import Pool
sys.path[:0] = ["src", "research/scratch"]
from prep import decode, logmel
ROOT = pathlib.Path("data/nonmusic"); SR, LEN = 32000, 75
KINDS = ("talk over a place", "talk", "a place", "near silence"); SHARE = (0.35, 0.20, 0.25, 0.20)
bytes_of = lambda wav: np.clip(np.round((np.asarray(logmel(wav), np.float32).reshape(-1, 40, 2).mean(2) + 6.0) * (255 / 12.0)), 0, 255).astype(np.uint8)
rms = lambda x: float(np.sqrt(np.mean(np.square(x)) + 1e-12))
BEATS = "beats" in sys.argv[1:]; NOISE = "noise" in sys.argv[1:]; KEPT = {}
NKINDS = ("steady hiss", "rumble", "swell", "crowd")      # "beats": only data/nonmusic/stream_beats.npy is written (the scenes are made again and must come out as stored)


def hiss(n, g):                                                    # noise falling off with pitch, as a room or a tape has
    f = np.fft.rfft(g.standard_normal(n)); f[1:] /= np.sqrt(np.arange(1, len(f))); f[0] = 0
    x = np.fft.irfft(f, n).astype(np.float32); return x / rms(x)


def colour(g, n, tilt):                                          # noise whose strength falls with pitch as 1 / f^tilt (0 white, 0.5 pink, 1 brown)
    f = np.fft.rfft(g.standard_normal(n)); f[1:] /= np.arange(1, len(f)) ** tilt; f[0] = 0
    x = np.fft.irfft(f, n).astype(np.float32); return x / rms(x)


def beats_of(x):                                                   # the beat finder (small0) on a scene, as it runs on a song: its chances of a beat and of a bar start, 50 frames a second
    import torch, scipy.signal
    from beats import track_steps
    from nets import drive, torch_runner
    if "run" not in KEPT: torch.set_num_threads(1); KEPT["run"] = torch_runner(torch.device("cpu"), beats="small0")
    logits = drive(track_steps(scipy.signal.resample_poly(x, 441, 640).astype(np.float32)), KEPT["run"])[0]
    p = 1 / (1 + np.exp(-logits.astype(np.float32))); n50 = LEN * 50; beat = np.zeros((n50, 2), np.uint8); beat[:min(len(p), n50)] = np.round(p[:n50] * 255)
    return beat


def to_level(x, level, music):                                     # to the loudness drawn for it, on the store's own scale
    b = bytes_of(x * (0.05 / rms(x))); return x * (0.05 / rms(x)) * np.exp((music - level - b.mean()) * 12 / 255)


def noise(job):
    i, kind, level, music = job; g = np.random.default_rng([20261204, i]); n = LEN * SR; t = np.arange(n) / SR
    wander = lambda lo, hi, every: np.interp(t, np.arange(0, LEN + every, every), g.uniform(lo, hi, int(LEN / every) + 2)).astype(np.float32)      # a slow random loudness curve
    if kind == "steady hiss": x = colour(g, n, g.uniform(0, 0.6))
    elif kind == "rumble": x = colour(g, n, g.uniform(0.8, 1.2))
    elif kind == "swell": x = colour(g, n, g.uniform(0.3, 0.9)) * wander(0.15, 1.0, g.uniform(2, 6))
    else:                                                          # crowd: many short random crackles (applause, rain), over a faint bed
        import scipy.signal
        imp = np.zeros(n, np.float32); k = int(g.uniform(20, 120) * LEN); imp[g.integers(0, n, k)] = g.lognormal(0, 0.5, k)
        env = scipy.signal.fftconvolve(imp, np.exp(-np.arange(int(0.05 * SR)) / (g.uniform(0.004, 0.02) * SR)))[:n]
        x = g.standard_normal(n).astype(np.float32) * env * wander(0.5, 1.0, g.uniform(3, 8)); x = x / rms(x) + 0.3 * colour(g, n, 0.5)
    x = to_level(np.asarray(x, np.float32), level, music)
    return i, kind, float(level), bytes_of(x), x, beats_of(x)


def talk(g, n, books):
    out = np.zeros(n, np.float32); at = int(g.uniform(0, 1.5) * SR)
    while at < n:
        files = sorted(books[int(g.integers(len(books)))].glob("*.flac")); g.shuffle(files)
        for f in files:
            w = decode(f, SR); k = min(len(w), n - at); out[at:at + k] = w[:k]; at += k + int(g.uniform(0.2, 1.5) * SR)
            if at >= n: break
    return out / rms(out[out != 0])


def place(g, n, sounds):
    kinds = [list(sounds)[int(i)] for i in g.choice(len(sounds), int(g.integers(1, 4)), replace=False)]; out = np.zeros(n, np.float32); at = 0
    while at < n:
        fs = sounds[kinds[int(g.integers(len(kinds)))]]; w = decode(fs[int(g.integers(len(fs)))], SR); k = min(len(w), n - at); out[at:at + k] += w[:k]
        at += k - int(g.uniform(0, 0.5) * SR) if g.random() < 0.8 else k + int(g.uniform(0.5, 4) * SR)      # mostly back to back, sometimes a gap
    return out / max(rms(out[out != 0]) if (out != 0).any() else 1.0, 1e-6)


def scene(job):
    i, kind, level, music = job; g = np.random.default_rng([20261120, i]); n = LEN * SR
    books = sorted(d for d in (ROOT / "librispeech").glob("LibriSpeech/dev-clean/*/*") if d.is_dir()); sounds = {}
    for row in csv.DictReader(open(next((ROOT / "esc50").glob("*/meta/esc50.csv")))):
        if row["category"] != "clock_tick": sounds.setdefault(row["category"], []).append(next((ROOT / "esc50").glob("*/audio")) / row["filename"])
    db = lambda lo, hi: 10 ** (-g.uniform(lo, hi) / 20)
    if kind == "talk over a place": x = talk(g, n, books) + db(3, 25) * place(g, n, sounds) + db(35, 50) * hiss(n, g)
    elif kind == "talk": x = talk(g, n, books) + db(20, 45) * hiss(n, g)
    elif kind == "a place": x = place(g, n, sounds) + db(35, 50) * hiss(n, g)
    else: x = (hiss(n, g) if g.random() < 0.6 else np.zeros(n, np.float32)) + (db(0, 10) * place(g, n, sounds) * (np.arange(n) < int(g.uniform(3, 10) * SR)) if g.random() < 0.3 else 0)
    x = np.asarray(x, np.float32)
    if (x != 0).any(): x = to_level(x, level, music)
    beat = beats_of(x) if BEATS else None
    return i, kind, float(level), bytes_of(x), x if i < 6 else None, beat


if __name__ == "__main__":
    n = next((int(a.split("=")[1]) for a in sys.argv[1:] if a.startswith("scenes=")), 40 if NOISE else 120)
    for name, arc in () if NOISE else (("librispeech", "dev-clean.tar.gz"), ("esc50", "ESC-50-master.zip")):          # each archive unpacked inside its own folder
        d = ROOT / name
        if not any(p.is_dir() for p in d.iterdir()):
            subprocess.run(["tar", "-xzf", arc] if arc.endswith("gz") else ["unzip", "-q", arc], cwd=d, check=True)
    mel = np.load("data/bars48w/train_mel.npy", mmap_mode="r"); g = np.random.default_rng(0); pick = np.sort(g.choice(len(mel), 20000, replace=False))
    lv = np.array([mel[i].mean() for i in pick]); music = float(np.median(lv))
    print(f"training songs, mean byte of a half bar: median {music:.0f} (5th-95th percentile {np.percentile(lv, 5):.0f}-{np.percentile(lv, 95):.0f})", flush=True)
    if NOISE:
        jobs = [(i, NKINDS[i % 4], g.uniform(-8, 36), music) for i in range(n)]      # bytes under the music's median: -8 = about 3 dB louder, 36 = about 15 dB under
        with Pool(8) as pool: res = sorted(pool.imap_unordered(noise, jobs), key=lambda r: r[0])
        at = np.cumsum([0] + [len(r[3]) for r in res]); np.save(ROOT / "noise_stream.npy", np.concatenate([r[3] for r in res]))
        np.save(ROOT / "noise_scenes.npy", np.array([[a, len(r[3])] for a, r in zip(at, res)], np.int64)); np.save(ROOT / "noise_beats.npy", np.concatenate([r[5] for r in res]))
        json.dump([{"scene": r[0], "kind": r[1], "bytes under the music": round(r[2], 1), "mean byte": round(float(r[3].mean()), 1)} for r in res], open(ROOT / "noise_scenes.json", "w"), indent=1)
        for k in NKINDS:
            m = [r[3].mean() for r in res if r[1] == k]; b = [r[5][:3500, 0].astype(np.float32).reshape(-1, 500).max(1).mean() / 255 for r in res if r[1] == k]
            print(f"  {k:12s} {len(m):3d} scenes, mean byte {np.mean(m):5.1f} (lowest {np.min(m):.0f}, highest {np.max(m):.0f}); the beat finder's surest beat per 10 s, mean {np.mean(b):.2f}")
        import soundfile as sf
        (ROOT / "examples").mkdir(exist_ok=True)
        for r in res[:4]:                                          # one of each kind, to listen to (one second at a time, as below)
            with sf.SoundFile(str(ROOT / "examples" / f"noise {r[0]:02d} {r[1]}.ogg"), "w", SR, 1, format="OGG", subtype="VORBIS") as f:
                for a in range(0, len(r[4]), SR): f.write(np.clip(r[4][a:a + SR], -1, 1))
        print(f"written {ROOT}/noise_*.npy: {at[-1] / 6000:.0f} minutes in {len(res)} scenes", flush=True); sys.exit()
    kinds = g.choice(len(KINDS), n, p=SHARE)
    jobs = [(i, KINDS[k], g.uniform(90, 170) if KINDS[k] == "near silence" else g.uniform(0, 68), music) for i, k in enumerate(kinds)]      # bytes under the music's median (68 = about 28 dB)
    with Pool(8) as pool: res = sorted(pool.imap_unordered(scene, jobs), key=lambda r: r[0])
    stream = np.concatenate([r[3] for r in res]); at = np.cumsum([0] + [len(r[3]) for r in res])
    if BEATS:
        assert np.array_equal(stream, np.load(ROOT / "stream.npy", mmap_mode="r")), "the scenes did not come out as stored"
        np.save(ROOT / "stream_beats.npy", np.concatenate([r[5] for r in res]))
        b = [r[5][:3500, 0].astype(np.float32).reshape(-1, 500).max(1).mean() / 255 for r in res]      # per scene: the surest beat per 10 s, averaged
        for k in KINDS: print(f"  {k:18s} the beat finder's surest beat per 10 s, mean {np.mean([x for x, r in zip(b, res) if r[1] == k]):.2f}")
        print("written stream_beats.npy (the stored stream reproduced byte for byte)"); sys.exit()
    np.save(ROOT / "stream.npy", stream); np.save(ROOT / "scenes.npy", np.array([[a, len(r[3])] for a, r in zip(at, res)], np.int64))
    json.dump([{"scene": r[0], "kind": r[1], "bytes under the music": round(r[2], 1), "mean byte": round(float(r[3].mean()), 1)} for r in res], open(ROOT / "scenes.json", "w"), indent=1)
    for k in KINDS:
        m = [r[3].mean() for r in res if r[1] == k]; print(f"  {k:18s} {len(m):3d} scenes, mean byte {np.mean(m):5.1f} (lowest {np.min(m):.0f}, highest {np.max(m):.0f})")
    print(f"written {ROOT}/stream.npy: {len(stream) / 6000:.0f} minutes in {len(res)} scenes, {stream.nbytes / 1e6:.0f} MB", flush=True)
    import soundfile as sf
    (ROOT / "examples").mkdir(exist_ok=True)
    for r in res[:6]:                                              # one second at a time: libsndfile dies on a long Ogg written at once (as src/generate.py notes)
        with sf.SoundFile(str(ROOT / "examples" / f"{r[0]:02d} {r[1]}.ogg"), "w", SR, 1, format="OGG", subtype="VORBIS") as f:
            for a in range(0, len(r[4]), SR): f.write(np.clip(r[4][a:a + SR], -1, 1))
