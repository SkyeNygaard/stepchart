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
          (the whole window so far; PyTorch may answer through arrows.cached, and it is exported as "one new step" like bars below)
  dur     h [B, 256], tok [B] int64                            -> logits [B, 4, 40]  (hold lengths per panel)
  bars    bars.BARS_IN: the whole window so far -> scores [B, V] for the newest bar. PyTorch answers through bars.cached;
          exported as "one new bar": the same inputs for the unread part only, plus kv [layers, 2, B, heads, kept bars,
          width] -> scores, kv_out (bars.unread says which part is unread; the caller keeps kv between calls)
Inputs and outputs are numpy arrays; outputs come back as a list in the order shown.
"""
import numpy as np

PLACER_IN = ("mel", "beat", "slot", "style", "pack", "meter", "lognps", "told")
ARROWS_IN = ("f", "sub", "bar", "prev", "slot", "style", "lognps", "aud", "pack", "meter", "sty", "ref", "refsim")


BARS_SEQ = ("feat", "prev", "ref", "refsim", "pos", "phase")      # the inputs with one row per item in view; the rest are one per chart
ARROWS_SEQ = ("f", "sub", "bar", "prev", "aud", "ref", "refsim")
FILL_SEQ = ("e", "prev", "ref", "refsim", "bef")                  # the rhythm writer's fill_step (src/writer.py, which lists fill_hear / fill_enc / fill_step)
STEPWISE = {"bars": (BARS_SEQ, True), "arrows": (ARROWS_SEQ, False), "fill_step": (FILL_SEQ, False)}   # networks that can keep their earlier work: (per-item inputs, half - see unread)


def unread(st, x, seq, half=False):
    """Bookkeeping for a network that keeps its earlier work (bars.cached, arrows.cached; the exported "one new item"
    networks in ort_runner and in the browser). x: a request, the whole window so far - one row per item in the inputs
    named in seq, one value per chart in the others. -> (lo, n): the network still has to read x[k][:, lo:] of those, on
    top of n kept items (0: start afresh). One item added to the rows of the call before: only that item. Anything else
    (new charts, a window that moved, drafts swapped): all of it - or, for a network whose window slides by one (half:
    the bar network), its newer half, so that it does not start over at every item. st: a dict kept between calls."""
    B, L = x["prev"].shape; n = st.get("n", -1); who = [x[k] for k in sorted(x) if k not in seq]
    same = st.get("B") == B and all(np.array_equal(a, b) for a, b in zip(who, st["who"]))
    if same and n < L and np.array_equal(x["prev"][:, L - 1 - n:L - 1], st["prev"]):
        lo = L - 1
    else:
        n = 0; lo = L - max(L // 2, 1) if half and same and L > 1 else 0
    st.update(B=B, who=[np.array(a) for a in who], n=n + L - lo, prev=x["prev"][:, lo - n:].copy())
    return lo, n


def step_through(layers, h, kv, n):
    """PyTorch: a pre-norm transformer's layers on the new items only (h [B, new, d]), each looking back at the keys and
    values kept from the n items read before (kv: one (keys, values) per layer or None, grown here). -> h"""
    import torch, torch.nn.functional as F
    B, m = h.shape[:2]; H = layers[0].self_attn.num_heads
    see = torch.ones(m, n + m, dtype=torch.bool).tril(n)         # a new item sees every kept item and the new ones up to itself
    for i, layer in enumerate(layers):
        a = layer.self_attn; q, k, v = (z.reshape(B, m, H, -1).transpose(1, 2) for z in F.linear(layer.norm1(h), a.in_proj_weight, a.in_proj_bias).chunk(3, -1))
        if kv[i] is not None:
            k, v = torch.cat([kv[i][0], k], 2), torch.cat([kv[i][1], v], 2)
        kv[i] = (k, v)
        h = h + a.out_proj(F.scaled_dot_product_attention(q, k, v, attn_mask=see).transpose(1, 2).reshape(B, m, -1))
        h = h + layer.linear2(F.gelu(layer.linear1(layer.norm2(h))))
    return h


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
            elif name == "dur":
                out = [arrow.dur_logits(ten("h"), ten("tok"))]
            else:                                              # (the rhythm writer's requests are answered by writer.torch_answers: generate.fast_runner)
                raise KeyError(f"torch_runner: no network '{name}'")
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
        if name + "_kv" in meta:                               # exported as "one new item": what each layer made of the earlier
            seq, half = STEPWISE[name]; st = kept.setdefault(name, {})   # items goes in with the unread part, and comes back grown
            lo, n = unread(st, x, seq, half); layers, heads, width = meta[name + "_kv"]
            if not n:
                st["kv"] = np.zeros((layers, 2, len(x["prev"]), heads, 0, width), np.float32)
            *out, st["kv"] = call(name, {**{k: v[:, lo:] if k in seq else v for k, v in x.items()}, "kv": st["kv"]})
            return out
        return call(name, x)
    return run
