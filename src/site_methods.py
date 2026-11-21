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
METHODS = [   # id, name, meta, set, about. 11-21: freeze lengths from the arrow writer in all (the freeze model h1 removed)
    ("f10d", "Today's", "meta.json", {}, "This morning's public site, without the freeze model."),
    ("f11", "New", "meta.f11.json", {}, "New: trained to rest where there is no music."),
    ("f13", "Levelled", "meta.f13.json", {}, "New, hearing every song at the same loudness and told how sure the beat finder is."),
    ("f14", "Practised", "meta.f14.json", {}, "Levelled, and practised continuing its own writing (aimed at the fast bursts)."),
]

if __name__ == "__main__":
    out = [dict(id=i, name=n, about=a, meta=m, set=s) for i, n, m, s, a in METHODS if (MODELS / m).exists()]
    (MODELS / "methods.json").write_text(json.dumps(out, indent=1))
    print("methods.json:", ", ".join(m["id"] for m in out) or "none")
