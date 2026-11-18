"""Songs from Skye's library charted by the newest rhythm network, to play and rate in the local app (src/app.py, port
8811). The settings are those of the generator test g4 (NOTEBOOK 11-17): f5 (hears the whole song, writes left to right),
style drawn per chart for its level, the style counted once, sound-start filter on, levels exactly as asked.
Run through e2e_fill.py, which swaps in the network:
  env FILL=f5 CODE=level WAY=write GUIDE=1 DEV=cpu .venv/bin/python -W ignore research/scratch/e2e_fill.py \\
      research/scratch/play_new.py "King Kunta" "HUMBLE." ...
Each song <name> in songs/ gets a folder "songs/<name> (new writer)"; ratings of it carry models [.., "f5", ..]."""
import sys, os, json, pathlib, time, torch
import generate, library
TAG = os.environ.get("TAG", "new writer")                                          # the folder suffix (11-17 7:20 pm: f6's set is TAG="new writer v2")

meta = dict(json.load(open("runs/meta.json")), bars="b11s", dynamics=1.0)       # as g4 (the bar model is loaded but not used)
for name in sys.argv[1:]:
    t0 = time.time(); src = pathlib.Path("songs") / name / f"{name}.ogg"
    info = generate.make(src, title=f"{name} ({TAG})", meta=meta, dev=torch.device("cpu"), honest=True, relabel=False)
    f = pathlib.Path(info["folder"]) / "info.json"; info = json.loads(f.read_text())
    info["models"] = [meta["placer"], f"{os.environ['FILL']} (write, CODE=level, GUIDE=1)", meta["arrows"]]; f.write_text(json.dumps(info, indent=1))
    print(f"{name}: {len(info['charts'])} charts, levels {[c['level'] for c in info['charts']]}, {time.time() - t0:.0f} s", flush=True)
library.write_index()
