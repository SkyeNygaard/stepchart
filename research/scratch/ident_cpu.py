"""Is the generator's output the same after a code change? On the PROCESSOR, so it can run while the graphics chip is
busy. A few test cuts through generate.make with everything fixed, three ways:
  test   as src/endtoend.py runs it (levels as asked, arcade opening; honest and relabel as given)
  app    as the local app runs it (every rule on, the song's separated instruments as make() kept them)
  site   as the browser runs it (every rule on, no separated instruments)
each with the settings file as it is, and with the settings to be adopted (b11s, mixed rule, felt-level labels).
Writes the .sm files into <out>; run it in two checkouts and compare the folders (diff -rq, .sm only).
  python research/scratch/ident_cpu.py <out folder> [songs, default 3] [setting=value ...]
(settings: laid over both settings files - e.g. a rule switched off in the old code, to compare with code that has lost it)"""
import sys, json, pickle, pathlib, shutil, inspect, numpy as np, torch
sys.path[:0] = ["src", "research/scratch"]
from place import usable
from arrows import load_model as load_arrows
import generate
out = pathlib.Path(sys.argv[1]); n = int(sys.argv[2]) if len(sys.argv) > 2 else 3; shutil.rmtree(out, ignore_errors=True); dev = torch.device("cpu")
base = dict(json.load(open("runs/meta.json")), **{k: json.loads(v) for k, v in (a.split("=", 1) for a in sys.argv[3:])}); feel = json.load(open("runs/feel.json"))["w"]
new = dict(base, bars="b11s", bars_dial="feel", feel_from=2, label="feel", feel_tol=0.75, feel=feel, dynamics=1.0)
songs = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == "test" and usable(s) and s["style"] == "ddr_ac"][::9][:n]
lv = lambda c: c.get("level", c["meter"]); split = "relabel" in inspect.signature(generate.make).parameters      # this checkout has the filter and the relabelling apart
for name, meta in (("now", base), ("new", new)):
    models = (generate.load_placer(meta["placer"], dev)[0], load_arrows(meta["arrows"], dev))
    for s in songs:
        want = sorted({lv(c) for c in s["charts"] if c["slot"] < 5 and 1 <= lv(c) <= 19}); stems = None      # make() reads the separated instruments it kept for this file (data/hear/own)
        kw = dict(title=s["id"], style=s["style"], models=models, dev=dev, crop=0, seed=0)
        generate.make(s["audio"], out=out / name / "test", meta=dict(meta, ddr_intro=True), levels=want, honest=False, stems=stems, **kw)
        if split:                                                 # the filter on, the levels as asked
            generate.make(s["audio"], out=out / name / "test_filter", meta=dict(meta, ddr_intro=True), levels=want, honest=True, relabel=False, stems=stems, **kw)
        else:                                                     # a checkout from before the two were apart: the filter forced on inside bar_rhythms
            _br = generate.bar_rhythms
            def forced(meta_, wanted, probs, grid, *x, **k2): return (yield from _br(meta_, wanted, probs, grid, *x[:3], True, *x[4:], **k2))
            generate.bar_rhythms = forced
            generate.make(s["audio"], out=out / name / "test_filter", meta=dict(meta, ddr_intro=True), levels=want, honest=False, stems=stems, **kw); generate.bar_rhythms = _br
        generate.make(s["audio"], out=out / name / "app", meta=meta, honest=True, stems=stems, **kw)
        generate.make(s["audio"], out=out / name / "site", meta=dict(meta, vocal_led=False, inst_bias=[0, 0, 0, 0, 0]), honest=True, **kw)
        print(name, s["id"], "done", flush=True)
for f in out.rglob("*.ogg"): f.unlink()
print(len(list(out.rglob("*.sm"))), "charts files in", out)
