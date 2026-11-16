"""Where does the time go when one full-length song is charted? Seconds and network calls per stage, for today's
settings and for the cheaper rhythm options. python profile_song.py [audio file]"""
import sys, json, time, shutil, pathlib, collections
sys.path.insert(0, "src")
import numpy as np, torch
import nets, generate, hear
path = sys.argv[1] if len(sys.argv) > 1 else "Music/Kendrick Lamar -To Pimp a Butterfly (2015) [WEB]/03. King Kunta.mp3"
dev = torch.device("mps"); T = collections.defaultdict(float); N = collections.Counter(); runner = nets.torch_runner
def timed(*a, **k):
    run = runner(*a, **k)
    def f(name, x):
        t = time.time(); y = run(name, x); torch.mps.synchronize(); T[name] += time.time() - t; N[name] += 1; return y
    return f
nets.torch_runner = generate.torch_runner = timed
import bars as _bars; _cached = _bars.cached
def _timed_cached(model):
    run = _cached(model)
    def f(x):
        t = time.time(); y = run(x); T["bars"] += time.time() - t; N["bars"] += 1; return y
    return f
_bars.cached = _timed_cached
rows = sys.argv[2].split(",") if len(sys.argv) > 2 else None
out = pathlib.Path(__file__).parent / "profile_out"; base = json.load(open("runs/meta.json"))
t = time.time(); hear.stems({"audio": path}, "mps"); torch.mps.synchronize(); sep = time.time() - t
print(f"separating the song into instruments (done once per song, then kept): {sep:.1f} s")
for label, extra in (("as adopted (half bars, 8 drafts per level)", {}), ("half bars, 4 drafts (levels -1, 0, +1, +3)", {"bars_asks": [-1, 0, 1, 3]}), ("half bars, 2 drafts (levels 0, +2)", {"bars_asks": [0, 2]}),
                     ("half bars, 1 draft, no density dial", {"bars_dial": "none"}), ("whole bars b3, 8 drafts", {"bars": "b3"}), ("step-by-step chooser", {"rhythm": "steps"})):
    if rows and not any(r in label for r in rows): continue
    T.clear(); N.clear(); meta = dict(base, **{k: v for k, v in extra.items() if k != "rhythm"}); t = time.time()
    info = generate.make(path, title="profile", out=str(out), meta=meta, dev=dev, **({"rhythm": "steps"} if "rhythm" in extra else {}))
    torch.mps.synchronize(); total = time.time() - t; net = sum(T.values())
    print(f"{label}: {total:.1f} s for {len(info['charts'])} charts (levels {info['charts'][0]['level']}-{info['charts'][-1]['level']}) | " + ", ".join(f"{k} {T[k]:.1f} s in {N[k]} calls" for k in sorted(T, key=T.get, reverse=True)) + f" | everything else (decoding, features, choosing, writing files) {total - net:.1f} s", flush=True)
shutil.rmtree(out, ignore_errors=True)
