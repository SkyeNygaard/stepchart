"""The chart-writing methods the page offers side by side -> web/models/methods.json, which fills the page's "Method"
picker (web/app.js) and tells web/worker.js what each one runs. No methods.json: the page shows no picker and runs
models/meta.json, as before.

  python src/site_methods.py          after every src/export_onnx.py (--as <id> writes a method's meta.<id>.json)

A method: id (kept with every song and rating), name (short: the tag on a song), meta (its settings file in web/models, as
src/export_onnx.py wrote it), set (settings laid over that file before the generator reads it: a dial of src/writer.py,
or "style"), about (one plain sentence under the picker). Only methods whose settings file exists are written.
"""
import json, pathlib

MODELS = pathlib.Path(__file__).resolve().parent.parent / "web" / "models"
METHODS = [   # id, name, meta, set, about. 11-22: all with the freeze model h1 (removed 11-21, put back by Skye). Names for players 12-03; Steady and Flow described as measured on Skye's videos (NOTEBOOK 12-03)
    ("f10d", "Classic", "meta.json", {}, "The first version, and the busiest: it keeps stepping through quiet breaks."),
    ("f11", "Breather", "meta.f11.json", {}, "Takes a break when the music does."),
    ("f13", "Steady", "meta.f13.json", {}, "Breather with shorter bursts of fast steps, and the same chart whether a recording is loud or quiet."),
    ("f14", "Flow", "meta.f14.json", {}, "Steady, but it varies its rhythms more and repeats itself less."),
    ("f16", "Smooth", "meta.f16.json", {}, "Flow without the flurries: steps squeezed closer together than a sixteenth note are mostly gone."),   # 12-04 (NOTEBOOK "f16 results"; Skye: "Yes put on website")
]

if __name__ == "__main__":
    out = [dict(id=i, name=n, about=a, meta=m, set=s) for i, n, m, s, a in METHODS if (MODELS / m).exists()]
    (MODELS / "methods.json").write_text(json.dumps(out, indent=1))
    print("methods.json:", ", ".join(m["id"] for m in out) or "none")
