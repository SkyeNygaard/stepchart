"""Who runs the networks. The generator never calls a network itself: it yields (network name, inputs) and is sent back
the outputs. drive() answers with PyTorch on this computer; the web page answers the same requests with ONNX Runtime in
the browser (web/worker.js, using the files src/export_onnx.py writes), and ort_runner() answers with those same files
on this computer. So one copy of the generator serves both.

  beats   spect [1, t, 128]                                    -> logits [1, t, 2]   (Beat This! final0: beat, bar start)
  placer  mel [B, 2048, 80], beat [B, 2048, 11], slot, style, pack, meter [B] int64, lognps, told [B]  -> prob [B, 2048]
          (exported in two halves: placer_front mel, beat -> front [B, 2048, 256], the part that does not depend on the
          level, and placer_back front, slot, style, pack, meter, lognps, told -> prob; the browser runs the front once
          per window for all levels)
  arrows  f, sub, bar, prev, slot, style, lognps, aud, pack, meter, sty, ref, refsim (see arrows.Arrows) -> tok [B, 81], h [B, 256]
  dur     h [B, 256], tok [B] int64                            -> logits [B, 4, 40]  (hold lengths per panel)
  bars    bars.BARS_IN: the whole window so far -> scores [B, V] for the newest bar. PyTorch answers through bars.cached;
          exported as "one new bar": the same inputs for the unread part only, plus kv [layers, 2, B, heads, kept bars,
          width] -> scores, kv_out (bars.unread says which part is unread; the caller keeps kv between calls)
Inputs and outputs are numpy arrays; outputs come back as a list in the order shown.
"""
import numpy as np

PLACER_IN = ("mel", "beat", "slot", "style", "pack", "meter", "lognps", "told")
ARROWS_IN = ("f", "sub", "bar", "prev", "slot", "style", "lognps", "aud", "pack", "meter", "sty", "ref", "refsim")


def drive(gen, run):
    """Run a generator that yields (name, inputs) to the end, answering each request with run(name, inputs)."""
    try:
        req = next(gen)
        while True:
            req = gen.send(run(*req))
    except StopIteration as e:
        return e.value


def torch_runner(dev, placer=None, arrow=None, bars=None, beats="final0"):
    """run(name, inputs) with the PyTorch models (the beat tracker is loaded on first use; beats: which Beat This!
    checkpoint - "final0" is the large one, "small0" a tenth of its size)."""
    import torch
    nets = {}

    def run(name, x):
        ten = lambda k: torch.from_numpy(np.ascontiguousarray(x[k])).to(dev)
        with torch.no_grad():
            if name == "beats":
                if "beats" not in nets:
                    from beat_this.inference import load_model
                    nets["beats"] = load_model(beats, dev)
                o = nets["beats"](ten("spect"))
                out = [torch.stack([o["beat"], o["downbeat"]], -1)]
            elif name == "placer":
                out = [torch.sigmoid(placer(*map(ten, PLACER_IN))[:, 0])]
            elif name == "bars":                               # the bar-rhythm model (src/bars.py): scores for the newest bar
                from bars import BARS_IN
                out = [bars(*map(ten, BARS_IN))[:, -1]]
            elif name == "arrows":
                h = arrow(*map(ten, ARROWS_IN))[:, -1]
                out = [arrow.tok(h), h]
            else:
                out = [arrow.dur_logits(ten("h"), ten("tok"))]
        return [o.float().cpu().numpy() for o in out]
    return run


def ort_runner(model_dir="web/models"):
    """run(name, inputs) with ONNX Runtime on this computer's CPU, from the files src/export_onnx.py writes (listed in
    <model_dir>/meta.json "files", each stored in one or more parts): the browser's networks without a browser
    (generation without PyTorch, and the parity checks). Each network gets only the inputs its file declares (the
    exporter drops inputs a model ignores)."""
    import json, onnxruntime as ort
    meta = json.load(open(f"{model_dir}/meta.json")); files, sess, kept = meta["files"], {}, {}

    def call(name, x):
        if name not in sess:
            data = b"".join(open(f"{model_dir}/{p}", "rb").read() for p in files[name]["parts"])
            sess[name] = ort.InferenceSession(data, providers=["CPUExecutionProvider"])
        s = sess[name]
        return s.run(None, {i.name: np.ascontiguousarray(x[i.name]) for i in s.get_inputs()})

    def run(name, x):
        if name == "placer":
            return call("placer_back", dict(x, front=call("placer_front", x)[0]))
        if name == "bars" and "bars_kv" in meta:               # exported as "one new bar": what each layer made of the earlier
            from bars import unread                             # bars goes in with the unread part, and comes back grown
            lo, n = unread(kept, x); layers, heads, width = meta["bars_kv"]
            if not n:
                kept["kv"] = np.zeros((layers, 2, len(x["prev"]), heads, 0, width), np.float32)
            scores, kept["kv"] = call("bars", {**{k: v if v.ndim == 1 else v[:, lo:] for k, v in x.items()}, "kv": kept["kv"]})
            return [scores]
        return call(name, x)
    return run
