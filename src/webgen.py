"""The generator in the browser. web/worker.js runs this under Pyodide (numpy, no PyTorch) and answers its network
requests with ONNX Runtime Web: the same generate.py as on this computer, so a seed writes the same charts.

Two steps, so the visitor picks from the levels the song really carries before any arrows are written:
  analyse  beats, tempo, the steps of every level, and which levels the song carries (generate.timing_steps) - the
           expensive part. The song is kept here (one at a time) for write.
  write    arrows for the levels asked for (generate.arrow_charts; a second or so per level), and the .sm of every
           chart written so far (generate.sm_of). A chart's arrows depend only on its own steps and seed, so writing
           levels one at a time gives byte for byte the .sm that writing them all at once does.
The browser cannot wait for a network while Python runs, so the generators are driven by awaiting the worker's run()
for every request instead of nets.drive's plain call. Time spent per stage goes into info["timing"] (seconds).

Self-check (on this computer, needs ffmpeg): python src/webgen.py
"""
import io, json, math, pathlib, sys, tempfile, time, types
import numpy as np
try:
    import pkg_resources  # noqa: F401
except ImportError:       # simfile needs fs, and fs imports pkg_resources, which setuptools 81+ (Pyodide 314) no longer has.
    sys.modules["pkg_resources"] = types.SimpleNamespace(                    # fs only uses it to declare its namespace and
        declare_namespace=lambda name: None, iter_entry_points=lambda *a: iter(()))   # to find plug-ins: neither matters here
import prep, preview, rhythm
from generate import timing_steps, arrow_charts, sm_of
from chart import SLOT_NAMES
from place import WIN

SONG = {}            # the song analysed last: id, song (timing_steps' result), written ({index into song["todo"]: steps})
# Python time between two requests belongs to the work done in between
BETWEEN = {(None, "beats"): "beat spectrogram", ("beats", "placer"): "tempo grid", ("placer", None): "rhythm chooser"}


def resample(x, sr_in, sr_out):
    """Mono float32 x from sr_in to sr_out Hz as ffmpeg's default resampler does it (libswresample: Kaiser-windowed sinc,
    beta 9, 32 zero crossings, cutoff at 0.97 of the new Nyquist, one exact filter per output phase, mirrored ends);
    ffmpeg made every input the models were trained on. The browser's own resampler cuts at 0.9 of the new Nyquist:
    measured on one song, the timing model's top mel band came out 0.9 log units low and the beat tracker found 370
    beats instead of 358. This copy matches ffmpeg to 4e-7."""
    g = math.gcd(sr_in, sr_out); up, down = sr_out // g, sr_in // g      # output n sits at input sample n * down / up
    assert up <= 1024, "beyond 1024 phases ffmpeg interpolates between its filters; that is not copied"
    factor = min(1.0, 0.97 * sr_out / sr_in); taps = math.ceil(32 / factor); c = (taps - 1) // 2
    t = np.arange(taps)[None] - c - np.arange(up)[:, None] / up         # [phase, tap]: input sample minus output position
    h = np.sinc(factor * t) * np.i0(9 * np.sqrt(np.maximum(1 - (2 * t / taps) ** 2, 0)))
    h = (h / h[0].sum()).astype(np.float32)                              # ffmpeg scales every phase by phase 0's sum
    x = np.asarray(x, np.float32)
    xp = np.concatenate([x[c:0:-1], x, x[::-1][:taps], np.zeros(taps, np.float32)])   # start mirrored about sample 0
    y = np.empty(-(-len(x) * up // down), np.float32)
    for p in range(up):                                                  # outputs p, p+up, p+2up... share one filter
        ph, i0, out = p * down % up, p * down // up, y[p::up]
        for j in range(0, len(out), 1 << 16):     # in blocks: bounded memory (32-bit WebAssembly refuses views over 2 GB)
            rows = min(1 << 16, len(out) - j)
            out[j:j + rows] = np.lib.stride_tricks.as_strided(xp[i0 + down * j:], (rows, taps), (down * 4, 4), writeable=False) @ h[ph]
    return y


def js_trees(walk):
    """Make rhythm.load hand the rhythm chooser a tree walk in the worker's JavaScript (walk: trees -> function(rows,
    scores)) instead of numpy's: the chooser asks ~13,000 times per song about a handful of rows, and numpy's per-call
    overhead under Pyodide made that 13 s of a 2-minute song (JavaScript: about 0.02 ms a call). It must give exactly
    numpy's numbers - a decision sits on score + bias >= 0 - so it is checked against numpy here, on rows that sit on the
    trees' own thresholds and on missing values; on any difference numpy's walk is kept."""
    from pyodide.ffi import to_js
    from js import Object
    load = rhythm.load

    def js_load(path):
        net, info = load(path)
        a = dict(np.load(path))
        f = walk(to_js({k: a[k].astype(np.int32 if k in ("feat", "left", "right", "root") else np.uint8 if k == "nan_left" else np.float64)
                        if a[k].ndim else a[k].item() for k in ("feat", "thr", "nan_left", "left", "right", "value", "root", "depth", "base", "width")},
                       dict_converter=Object.fromEntries))

        def js_net(x):
            assert x.dtype == np.float32 and x.flags.c_contiguous and x.shape[1] == int(a["width"])
            out = np.empty(len(x)); f(x, out)
            return out
        rng = np.random.default_rng(0); x = np.empty((256, int(a["width"])), np.float32)
        for j in range(x.shape[1]):
            t = a["thr"][a["feat"] == j]
            x[:, j] = rng.choice(t, len(x)) if len(t) else 0.0
        x[rng.random(x.shape) < 0.05] = np.nan
        same = np.array_equal(js_net(x).view(np.int64), net(x).view(np.int64))
        print("rhythm chooser: JavaScript trees" if same else "rhythm chooser: JavaScript trees differ from numpy's - using numpy")
        return (js_net if same else net), info
    rhythm.load = js_load


KEPT = {}            # per network exported as "one new item": what it has read so far (nets.unread's notes; the kept work itself stays in the worker)
STEPS = {k[:-3] for k in json.load(open("models/meta.json")) if k.endswith("_kv")} if pathlib.Path("models/meta.json").exists() else set()


def unread_part(name, x):
    """A request to such a network (the whole window so far) -> its unread part, with "keep": how many items of kept work
    the worker builds it on (0: afresh)."""
    from nets import unread, STEPWISE
    seq, half = STEPWISE[name]; lo, n = unread(KEPT.setdefault(name, {}), x, seq, half)
    return {**{k: v[:, lo:] if k in seq else v for k, v in x.items()}, "keep": np.array([n], np.int64)}


async def drive(gen, run, clock, on_request=lambda name, x: None):
    """nets.drive, awaiting run(name, inputs) -> Promise of [[dims, Float32Array], ...] (src/nets.py's output order);
    inputs go as {input name: [onnx type ("float32" | "int64"), Float32Array | BigInt64Array, dims]}, an ort.Tensor's
    arguments. clock[stage] += seconds: Python's work between two requests, and each network's."""
    from pyodide.ffi import to_js
    from js import Object
    last, prev = [time.perf_counter()], None

    def lap(key):
        now = time.perf_counter(); clock[key] = clock.get(key, 0.0) + now - last[0]; last[0] = now
    try:
        name, x = next(gen)
        while True:
            lap("python: " + BETWEEN.get((prev, name), "arrows" if name == "dur" else name))
            clock[name + " requests"] = clock.get(name + " requests", 0) + 1
            on_request(name, x)
            if name in STEPS:
                x = unread_part(name, x)
            out = await run(name, to_js({k: (str(v.dtype), np.ascontiguousarray(v).ravel(), list(v.shape)) for k, v in x.items()},
                                        dict_converter=Object.fromEntries))
            out = [np.frombuffer(d.to_bytes(), np.float32).reshape(dims.to_py()) for dims, d in out]
            lap("network: " + name)
            prev = name
            name, x = gen.send(out)
    except StopIteration as e:
        lap("python: " + BETWEEN.get((prev, None), "arrows"))
        return e.value


async def analyse(id, wav, rate, title, artist, music, run, progress):
    """wav: Float32Array, the song in mono at `rate` Hz, mixed down as ffmpeg's -ac 1 does ((L+R)/sqrt 2) and not resampled
    by the browser (see resample); made into the 32 kHz and 22.05 kHz versions the models read here.
    progress(stage, done, total, text): stages resample, spectrogram, beats, then steps (done/total = levels; with the bar
    network) or placer (done/total = levels) and rhythm (the chooser); total 0 = not known. Returns JSON {"levels": [{level, slot, difficulty, steps, steps_per_second}], "info"}: the levels this
    song carries, easiest first (difficulty = the StepMania name of slot 0-4: Beginner ... Challenge)."""
    SONG.clear(); KEPT.clear()
    clock, t0 = {}, time.perf_counter()
    progress("resample", 0, 1, "reading the sound")
    w = np.frombuffer(wav.to_bytes(), np.float32)
    w32, w22 = resample(w, int(rate), prep.SR), resample(w, int(rate), 22050)
    clock["python: resample"] = time.perf_counter() - t0
    progress("spectrogram", 0, 1, "reading the sound")
    mel = prep.logmel(w32)
    clock["python: spectrogram"] = time.perf_counter() - t0 - clock["python: resample"]
    meta = json.load(open("models/meta.json"))
    T, nlev = mel.shape[0], len(meta["levels"])
    nbeat = len(range(-6, len(w22) // 441 + 1 - 6, 1488))                          # beats.track_steps' chunks
    s = list(range(0, max(T - WIN, 0) + 1, WIN // 2))
    per_level, seen = -(-(len(s) + (s[-1] + WIN < T)) // 16), {}                    # place3.predict_steps' requests per level
    # With the bar network each level's timing is asked just before its rhythm (generate.timing_steps), so the two are one
    # stage, "steps", counted by levels whose timing has begun; reported as two they made the page's bar jump back and forth.
    stage = "steps" if meta.get("bars") or meta.get("fill") else "placer"
    levels_begun = set()

    def on_request(name, x):
        seen[name] = seen.get(name, 0) + 1
        if name == "beats":
            progress("beats", seen[name] - 1, nbeat, "finding the beat")
        elif name == "fill_enc" and int(x["meter"][0]) not in levels_begun:      # the rhythm writer: one level after another
            levels_begun.add(int(x["meter"][0])); progress("steps", len(levels_begun) - 1, nlev, f"level {len(levels_begun)} of {nlev}")
        elif name == "placer" and (seen[name] % per_level == 1 or per_level == 1):
            done = (seen[name] - 1) // per_level
            progress(stage, done, nlev, f"level {done + 1} of {nlev}")

    async def run_(name, x):
        out = await run(name, x)
        if stage == "placer" and seen[name] == nlev * per_level:                   # the last timing request: next comes
            progress("rhythm", 0, 0, "choosing steps")                              # the rhythm chooser, with no requests
        return out
    song = await drive(timing_steps(mel, w22, title, artist, music, meta), run_, clock, on_request)
    SONG.update(id=id, song=song, written={}, clock=clock)
    levels = [dict(level=c["level"], slot=c["slot"], difficulty=SLOT_NAMES[c["slot"]], steps=len(c["t"]), steps_per_second=round(float(c["nps"]), 2))
              for c in song["todo"]]
    info = dict(song["info"], title=song["title"], artist=song["artist"], seconds=round(T / 100, 1), timing=tidy(clock))
    return json.dumps({"levels": levels, "info": info})


async def write(id, levels, run, progress):
    """Arrows for the given level numbers (or "all") of the song analysed last, if its id is `id`.
    progress("arrows", steps written, steps to write, text). Returns JSON {"sm": .sm text of every chart written so far,
    "chart": preview.chart_json of it, "written": their levels, "complete": every level written, "info"}, or
    {"error": "no-analysis"} when the song with that id is not the one held here."""
    if SONG.get("id") != id:
        return json.dumps({"error": "no-analysis"})
    song, written, clock = SONG["song"], SONG["written"], SONG["clock"]
    todo = song["todo"]
    have = [c["level"] for c in todo]
    want = have if levels == "all" else [int(v) for v in levels]
    assert set(want) <= set(have), f"levels {sorted(set(want) - set(have))} are not among this song's levels {have}"
    which = [i for i, lv in enumerate(have) if lv in want and i not in written]
    total, done = sum(len(todo[i]["t"]) for i in which), [0]

    def on_request(name, x):
        if name == "arrows":                    # one request per step position, for every chart still writing
            done[0] = min(done[0] + len(x["f"]), total)
            if done[0] == len(x["f"]) or done[0] % 128 < len(x["f"]):
                progress("arrows", done[0], total, f"writing arrows ({done[0]} of {total} steps)")
    if which:
        progress("arrows", 0, total, f"writing arrows (0 of {total} steps)")
        written.update(await drive(arrow_charts(song, which), run, clock, on_request))
    t = time.perf_counter()
    sm, info = sm_of(song, written)
    path = pathlib.Path(tempfile.mkdtemp()) / "song.sm"
    path.write_text(sm)
    chart = preview.chart_json(path)                  # read back through simfile: what StepMania will see
    clock["python: finish"] = clock.get("python: finish", 0.0) + time.perf_counter() - t
    info["timing"] = tidy(clock)
    return json.dumps({"sm": sm, "chart": chart, "written": sorted(todo[i]["level"] for i in written), "complete": len(written) == len(todo), "info": info})


def tags(file):
    """JSON {"title", "artist"} from a song file's own tags (ID3, MP4/MOV, Vorbis comments, FLAC, WAV, AIFF, ASF), "" for
    one it lacks; {} for a file tinytag cannot read. file: the visitor's JS File, read in place (only the bytes the tag
    reader asks for: a video's tags sit in a small box, at either end)."""
    from js import FileReaderSync
    from tinytag import TinyTag

    class Raw(io.RawIOBase):
        pos = 0
        def readable(self): return True
        def seekable(self): return True
        def tell(self): return self.pos
        def seek(self, off, whence=0):
            self.pos = max(0, (0, self.pos, file.size)[whence] + off)
            return self.pos
        def readinto(self, b):
            data = FileReaderSync.new().readAsArrayBuffer(file.slice(self.pos, self.pos + len(b))).to_bytes()
            b[:len(data)] = data; self.pos += len(data)
            return len(data)
    try:
        t = TinyTag.get(file_obj=io.BufferedReader(Raw()), duration=False)
    except Exception:            # not a format it knows, or broken tags: the page keeps what it guessed from the file name
        return json.dumps({})
    return json.dumps({k: (getattr(t, k) or "").strip(" \0") for k in ("title", "artist")})


def tidy(clock):
    return {k: round(v, 3) if isinstance(v, float) else v for k, v in sorted(clock.items())}


if __name__ == "__main__":   # resample against ffmpeg itself, on noise plus a tone near the top of the band
    import subprocess
    sr = 48000; n = np.arange(3 * sr + 17)
    x = (0.3 * np.random.default_rng(0).standard_normal(len(n)) + 0.5 * np.sin(2 * np.pi * 15000 * n / sr)).astype(np.float32)
    for sr_in, sr_out in [(48000, 32000), (48000, 22050), (44100, 32000), (44100, 22050)]:
        ff = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(sr_in), "-ac", "1", "-i", "-", "-ar", str(sr_out),
                                           "-f", "f32le", "-"], input=x.tobytes(), capture_output=True, check=True).stdout, np.float32)
        y = resample(x, sr_in, sr_out)
        assert len(y) == len(ff) and np.abs(y - ff).max() < 1e-5, (sr_in, sr_out, len(y), len(ff), np.abs(y[:len(ff)] - ff[:len(y)]).max())
    print("webgen.py self-check passed")
