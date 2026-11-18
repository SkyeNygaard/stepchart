"""Where one song's time goes in the local tool with the fill-in network (NOTEBOOK 11-17, "Plan: where a song's time
goes with f6"): generate.make as play_new.py runs it (processor, the b11s settings, levels 1-19 as asked), with a clock
on each stage and on every network request by name. Charts go to a temporary folder; prints one table per song.
Run through e2e_fill.py, which swaps in the network:
  env FILL=f6 CODE=level WAY=write GUIDE=1 DEV=cpu [FAST=1] .venv/bin/python -W ignore research/scratch/e2e_fill.py \\
      research/scratch/time_song.py runs/speedtest/dance.ogg ..."""
import sys, os, json, time, collections, tempfile, pathlib, hashlib, torch
sys.path.insert(0, "src")
import generate, preview

T, N = collections.defaultdict(float), collections.Counter()


def clock(name, f, gen=False):
    def plain(*a, **k):
        t0 = time.time(); r = f(*a, **k); T[name] += time.time() - t0; N[name] += 1; return r

    def generator(*a, **k):                                      # a stage that asks the runner for networks: its networks are inside its time
        t0 = time.time(); r = yield from f(*a, **k); T[name] += time.time() - t0; N[name] += 1; return r
    return generator if gen else plain


inner = generate.fast_runner
def fast_runner(*a):
    run = inner(*a)
    return lambda name, x: clock(f"  network '{name}'", run)(name, x)


generate.fast_runner = fast_runner
for fn, name, gen in (("decode", "read the file (ffmpeg)", False), ("logmel", "spectrogram", False), ("track_steps", "beat tracker", True),
                      ("tempo_map", "tempo grid", False), ("predict_steps", "timing network", True), ("bar_rhythms", "rhythm: fill-in network, all levels", True),
                      ("arrow_charts", "arrows and freezes, all levels", True), ("sm_of", "write the .sm", False),
                      ("load_placer", "load the timing network", False), ("load_arrows", "load the arrow network", False)):
    setattr(generate, fn, clock(name, getattr(generate, fn), gen))
preview.write = clock("play page", preview.write)
meta = dict({k: v for k, v in json.load(open("runs/meta.json")).items() if k != "fill"}, bars="b11s", dynamics=1.0)    # (as play_new.py: e2e_fill swaps the bar path)
if os.environ.get("WRITER"):                                     # 11-17: the writer through src/writer.py (generate's "fill" setting) instead of e2e_fill's swap
    meta = dict({k: v for k, v in meta.items() if k != "bars"}, fill=os.environ["WRITER"])
for path in sys.argv[1:]:
    T.clear(); N.clear(); t0 = time.time()
    info = generate.make(path, meta=meta, dev=torch.device("cpu"), honest=True, relabel=False, out=tempfile.mkdtemp())
    total = time.time() - t0; top = sum(v for k, v in T.items() if not k.startswith(" "))
    sm = next(pathlib.Path(info["folder"]).glob("*.sm")).read_bytes()
    print(f"{path}: {info['seconds']:.0f} s of music, {len(info['charts'])} charts, {total:.1f} s in all; .sm fingerprint {hashlib.md5(sm).hexdigest()[:12]}")
    for k, v in sorted(T.items(), key=lambda kv: (kv[0].startswith(" "), -kv[1])):
        print(f"  {v:6.1f} s  {k} ({N[k]} calls)")
    print(f"  {total - top:6.1f} s  the rest (the Ogg copy, folders, Python between stages)", flush=True)
