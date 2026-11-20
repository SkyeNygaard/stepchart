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
METHODS = [   # id, name, meta, set, about
    ("f10d", "Today's", "meta.json", {}, "Today's site."),
    ("f9t", "18 Nov", "meta.f9t.json", {}, "The 18 November writer."),
    ("f11", "New", "meta.f11.json", {}, "New: trained to rest where there is no music."),
    ("f11-fan", "New, fan style", "meta.f11.json", {"style": "community", "pack": None}, "New, in fan-chart style instead of arcade style."),
    ("f11-likely", "New, likelier", "meta.f11.json", {"fill_cool": 0.7}, "New, picking the likelier rhythm more often."),
    ("f11-lighter", "New, lighter", "meta.f11.json", {"pace_scale": 0.9}, "New, a tenth fewer steps at every level."),
    ("f11-nofreeze", "New, no freeze model", "meta.f11.json", {"hold_model": None}, "New, with freeze lengths from the arrow writer instead of the separate freeze model."),
    ("lean", "Simpler", "meta.lean.json", {}, "Simpler: told only tempo, pace and style."),
    ("lean2", "Simpler, two bars", "meta.lean2.json", {}, "Simpler, hearing two bars at a time."),
    ("f13", "Levelled", "meta.f13.json", {}, "Hears every song at the same loudness, and is told how sure the beat finder is."),
    ("f13-nobeat", "Levelled, beat not told", "meta.f13.json", {"fill_beat": False}, "The same, without the beat finder's sureness."),
    ("f14", "Practised", "meta.f14.json", {}, "Levelled, and practised continuing its own writing (aimed at the fast bursts)."),
]

if __name__ == "__main__":
    out = [dict(id=i, name=n, about=a, meta=m, set=s) for i, n, m, s, a in METHODS if (MODELS / m).exists()]
    (MODELS / "methods.json").write_text(json.dumps(out, indent=1))
    print("methods.json:", ", ".join(m["id"] for m in out) or "none")
