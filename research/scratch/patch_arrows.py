"""The arrow network keeps its earlier work, here and in the browser (as the bar network does). Needs the look-back that
grows and restarts (arrows_grow, benchmarked first) as the only behaviour. One bookkeeping function and one layer loop
for both networks (nets.unread, nets.step_through). Every new Python file content is compiled before anything is written.
  python patch_arrows.py [--dry]"""
import pathlib, sys
edits = {}
def sub(path, old, new):
    s = edits.get(path) or pathlib.Path(path).read_text(); assert s.count(old) == 1, (path, s.count(old), old[:80]); edits[path] = s.replace(old, new)

# ------------------------------------------------------------ nets.py: the bookkeeping and the layer loop, shared
sub("src/nets.py", '''def drive(gen, run):''', '''BARS_SEQ = ("feat", "prev", "ref", "refsim", "pos", "phase")      # the inputs with one row per item in view; the rest are one per chart
ARROWS_SEQ = ("f", "sub", "bar", "prev", "aud", "ref", "refsim")
STEPWISE = {"bars": (BARS_SEQ, True), "arrows": (ARROWS_SEQ, False)}   # networks that can keep their earlier work: (per-item inputs, half - see unread)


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


def drive(gen, run):''')
sub("src/nets.py", '''        if name == "bars" and "bars_kv" in meta:               # exported as "one new bar": what each layer made of the earlier
            from bars import unread                             # bars goes in with the unread part, and comes back grown
            lo, n = unread(kept, x); layers, heads, width = meta["bars_kv"]
            if not n:
                kept["kv"] = np.zeros((layers, 2, len(x["prev"]), heads, 0, width), np.float32)
            scores, kept["kv"] = call("bars", {**{k: v if v.ndim == 1 else v[:, lo:] for k, v in x.items()}, "kv": kept["kv"]})
            return [scores]''', '''        if name + "_kv" in meta:                               # exported as "one new item": what each layer made of the earlier
            seq, half = STEPWISE[name]; st = kept.setdefault(name, {})   # items goes in with the unread part, and comes back grown
            lo, n = unread(st, x, seq, half); layers, heads, width = meta[name + "_kv"]
            if not n:
                st["kv"] = np.zeros((layers, 2, len(x["prev"]), heads, 0, width), np.float32)
            *out, st["kv"] = call(name, {**{k: v[:, lo:] if k in seq else v for k, v in x.items()}, "kv": st["kv"]})
            return out''')
sub("src/nets.py", '''  arrows  f, sub, bar, prev, slot, style, lognps, aud, pack, meter, sty, ref, refsim (see arrows.Arrows) -> tok [B, 81], h [B, 256]''',
    '''  arrows  f, sub, bar, prev, slot, style, lognps, aud, pack, meter, sty, ref, refsim (see arrows.Arrows) -> tok [B, 81], h [B, 256]
          (the whole window so far; PyTorch may answer through arrows.cached, and it is exported as "one new step" like bars below)''')

# ------------------------------------------------------------ bars.py: uses the shared pieces
s = edits.get("src/bars.py") or pathlib.Path("src/bars.py").read_text()
i, j = s.index("def unread(st, x):"), s.index("def cached(model):"); edits["src/bars.py"] = s[:i] + s[j:]
sub("src/bars.py", '''    H, st, kv = model.tf.layers[0].self_attn.num_heads, {}, [None] * len(model.tf.layers)
''', '''    from nets import unread, step_through, BARS_SEQ
    st, kv = {}, [None] * len(model.tf.layers)
''')
s = edits["src/bars.py"]; i = s.index('        B = len(x["prev"]); lo, n = unread(st, x)'); j = s.index("        return [out.float().numpy()]", i)
edits["src/bars.py"] = s[:i] + '''        lo, n = unread(st, x, BARS_SEQ, True)
        if not n:
            kv[:] = [None] * len(kv)
        t = {k: torch.from_numpy(np.ascontiguousarray(x[k][:, lo:] if k in BARS_SEQ else x[k])) for k in BARS_IN}
        with torch.no_grad():
            h = model.feat(t["feat"]) + model.prev(t["prev"]) + model.ref(t["ref"]) + model.refsim(t["refsim"]) + model.pos(t["pos"]) + model.phase(t["phase"])
            h = h + (model.slot(t["slot"]) + model.meter(t["meter"]) + model.pack(t["pack"]) + model.fam(t["fam"]) + model.code(t["code"])).unsqueeze(1)
            out = model.out(model.norm(step_through(model.tf.layers, h, kv, n)[:, -1]))
''' + s[j:]

# ------------------------------------------------------------ arrows.py: the growing look-back is the behaviour; cached()
sub("src/arrows.py", '''WRITE_CTX = 96        # earlier steps the writer looks back on when generating. Trained with up to 192, but measured on
                      # validation charts the uncertainty is 1.15 with 64-128 steps of history against 1.11 with 128-192,
                      # and half the window makes chart writing about twice as fast.
''', '''# When writing, the network is shown a window that grows to the CTX steps it was trained on and then begins again from its
# newer half (arrow_steps): a step looks back CTX/2 to CTX steps. Until 2026-11-16 it was the last 96 steps, sliding by
# one - but the network numbers a step by its place in the window, so then every earlier step changed place at every
# step and all 96 had to be read again; with a window that only grows, what the network made of the earlier steps is
# kept (cached). (On validation charts the uncertainty is 1.15 with 64-128 steps of history against 1.11 with 128-192.)
''')
sub("src/arrows.py", '''inst=(0.0, 0.0, 0.0, 0.0, 0.0), hold_temp=1.0, hold_fit=None, hold_model=None, grow=False):''', '''inst=(0.0, 0.0, 0.0, 0.0, 0.0), hold_temp=1.0, hold_fit=None, hold_model=None):''')
sub("src/arrows.py", '''        # the earlier steps the network is shown: the last WRITE_CTX, sliding by one - or (grow, trial) from a start that only
        # moves every CTX/2 steps: the window grows to the CTX steps the network was trained on and then begins again from
        # its newer half, so a step looks back CTX/2 to CTX steps and all but the newest step are as in the call before
        a = max(0, (i // (CTX // 2) - 1) * (CTX // 2)) if grow else max(0, i + 1 - WRITE_CTX)''', '''        a = max(0, (i // (CTX // 2) - 1) * (CTX // 2))          # the window's start moves only every CTX/2 steps (see the top of this file)''')
sub("src/arrows.py", '''def echo_plan(beat, rng, mirror=0.0, copy=0.0, far=None, shape=0.0):''', '''def cached(model):
    """run(x) -> [tok, h] for the newest step, as nets.torch_runner gives them for an "arrows" request - but only the steps
    not read yet go through the network (nets.unread: arrow_steps' window only grows between restarts, so that is one
    step at a time, and the whole window once per CTX/2 steps and when a chart of the batch ends). Give it a model on
    the CPU: the calls are too small for a GPU to pay."""
    from nets import unread, step_through, ARROWS_SEQ, ARROWS_IN
    st, kv = {}, [None] * len(model.tf.layers)

    def run(x):
        lo, n = unread(st, x, ARROWS_SEQ)
        if not n:
            kv[:] = [None] * len(kv)
        t = {k: torch.from_numpy(np.ascontiguousarray(x[k][:, lo:] if k in ARROWS_SEQ else x[k])) for k in ARROWS_IN}
        with torch.no_grad():
            h = model.feat(t["f"]) + model.sub(t["sub"]) + model.bar(t["bar"]) + model.prev(t["prev"]) + model.posn(torch.arange(lo, lo + t["f"].shape[1]))
            if model.use_ref:
                h = h + model.ref(t["ref"]) + model.refsim(t["refsim"])
            if model.use_audio:
                h = h + model.aud(t["aud"])
            h = h + (model.slot(t["slot"]) + model.style(t["style"]) + model.nps(t["lognps"].unsqueeze(-1))).unsqueeze(1)
            if model.n_packs:
                h = h + (model.pack(t["pack"]) + model.meter(t["meter"]) + model.sty(t["sty"])).unsqueeze(1)
            h = model.norm(step_through(model.tf.layers, h, kv, n)[:, -1])
            return [model.tok(h).float().numpy(), h.float().numpy()]
    return run


def echo_plan(beat, rng, mirror=0.0, copy=0.0, far=None, shape=0.0):''')

# ------------------------------------------------------------ generate.py: the kept-work arrow network when making a song here
sub("src/generate.py", '''    if meta.get("arrows_grow"):                                   # (trial) the arrow writer's look-back grows to 192 steps and restarts from 96
        echo["grow"] = True
''', '')
sub("src/generate.py", '''    run = torch_runner(dev, placer, arrow, beats=meta.get("beats", "final0"))
    if not meta.get("bars"):
        return run
    import bars
    fast = bars.cached(bars_model(meta, "cpu"))
    return lambda name, x: fast(x) if name == "bars" else run(name, x)''', '''    run = torch_runner(dev, placer, arrow, beats=meta.get("beats", "final0"))
    import arrows
    if meta["arrows"] not in _ARROWS_CPU:
        _ARROWS_CPU[meta["arrows"]] = load_arrows(meta["arrows"], "cpu")
    fast = {"arrows": arrows.cached(_ARROWS_CPU[meta["arrows"]])}
    if meta.get("bars"):
        import bars
        fast["bars"] = bars.cached(bars_model(meta, "cpu"))
    return lambda name, x: fast[name](x) if name in fast else run(name, x)''')
sub("src/generate.py", '''_BARS = {}
''', '''_BARS = {}
_ARROWS_CPU = {}                                                  # the arrow network on the CPU, for arrows.cached (fast_runner)
''')
sub("src/generate.py", '''    """nets.torch_runner, with the bar-rhythm model answered by bars.cached on the CPU (a third of the time for a song)."""''',
    '''    """nets.torch_runner, with the bar-rhythm model and the arrow model answered by bars.cached and arrows.cached on the CPU
    (the bar model: a third of the time for a song)."""''')

# ------------------------------------------------------------ export_onnx.py: both networks as "one new item"
s = edits.get("src/export_onnx.py") or pathlib.Path("src/export_onnx.py").read_text()
i, j = s.index("def bars_out(m, feat, prev, ref, refsim, pos, phase, slot, meter, pack, fam, code, kv):"), s.index("def export(net, example, names, outs, dyn, path):")
edits["src/export_onnx.py"] = s[:i] + '''def kept_layers(tf, h, kv):
    """A pre-norm nn.TransformerEncoder in eval mode, written out in plain operations, on the items not read yet
    (h [B, new, d]) on top of kv [layers, 2, B, heads, kept items, width] - what each layer made of the items read before
    (its keys and values; none kept: that axis has length 0). -> h, kv grown by the new items. nets.step_through's
    arithmetic; the parity check compares both with the real models."""
    assert tf.norm is None and all(l.norm_first and l.self_attn.batch_first for l in tf.layers)
    new, n = h.shape[1], kv.shape[4]
    see = torch.arange(n + new).unsqueeze(0) <= torch.arange(new).unsqueeze(1) + n     # a new item sees every kept item and the new ones up to itself
    mask = torch.zeros(new, n + new).masked_fill(~see, float("-inf")); grown = []
    for i, l in enumerate(tf.layers):
        a = l.self_attn
        q, k, v = F.linear(l.norm1(h), a.in_proj_weight, a.in_proj_bias).unflatten(-1, (3, a.num_heads, a.head_dim)).permute(2, 0, 3, 1, 4)
        k, v = torch.cat([kv[i, 0], k], 2), torch.cat([kv[i, 1], v], 2); grown.append(torch.stack([k, v]))
        h = h + a.out_proj((torch.softmax(q @ k.transpose(-1, -2) * a.head_dim ** -0.5 + mask, -1) @ v).transpose(1, 2).flatten(2))
        h = h + l.linear2(l.activation(l.linear1(l.norm2(h))))
    return h, torch.stack(grown)


def bars_out(m, feat, prev, ref, refsim, pos, phase, slot, meter, pack, fam, code, kv):
    """The bar network as "one new bar" (bars.cached): the inputs for the bars not read yet, and kv (kept_layers) -> the
    scores of the newest bar, and kv grown. Read whole, the network re-read up to 128 half bars for every half bar
    written: 41 ms a call in a browser against 4."""
    h = m.feat(feat) + m.prev(prev) + m.ref(ref) + m.refsim(refsim) + m.pos(pos) + m.phase(phase)
    h = h + (m.slot(slot) + m.meter(meter) + m.pack(pack) + m.fam(fam) + m.code(code)).unsqueeze(1)
    h, kv = kept_layers(m.tf, h, kv)
    return m.out(m.norm(h[:, -1])), kv


def arrows_out(m, f, sub, bar, prev, slot, style, lognps, aud, pack, meter, sty, ref, refsim, kv):
    """The arrow network as "one new step" (arrows.cached): a step's place in the window is the number of steps kept."""
    x = m.feat(f) + m.sub(sub) + m.bar(bar) + m.prev(prev) + m.posn(torch.arange(f.shape[1]) + kv.shape[4])
    if m.use_ref:
        x = x + m.ref(ref) + m.refsim(refsim)
    if m.use_audio:
        x = x + m.aud(aud)
    x = x + (m.slot(slot) + m.style(style) + m.nps(lognps.unsqueeze(-1))).unsqueeze(1)
    if m.n_packs:
        x = x + (m.pack(pack) + m.meter(meter) + m.sty(sty)).unsqueeze(1)
    x, kv = kept_layers(m.tf, x, kv)
    h = m.norm(x[:, -1])
    return m.tok(h), h, kv


''' + s[j:]
sub("src/export_onnx.py", '''    xa, tf = ex("arrows"), arrow.tf
    arrow.tf = Encoder(tf)
    export(Wrap(arrow, arrows_out), xa, ARROWS_IN, ["tok", "h"], {**{k: bl if xa[k].ndim > 1 and k != "sty" else b for k in ARROWS_IN}, "tok": b, "h": b},
           out / "arrows.onnx")
    arrow.tf = tf
''', '''    def kept_example(x, seq, net):                              # a request's newer half, on top of three kept items: what the "one new item" networks are traced on
        a0 = net.tf.layers[0].self_attn; dims = [len(net.tf.layers), a0.num_heads, a0.head_dim]
        x = {k: v[:, v.shape[1] // 2:] if k in seq else v for k, v in x.items()}
        return dict(x, kv=np.random.default_rng(0).normal(size=(dims[0], 2, len(x["prev"]), dims[1], 3, dims[2])).astype(np.float32)), dims
    kept_dyn = {"kv": {2: "b", 4: "n"}, "kv_out": {2: "b", 4: "n_l"}}
    xa, arrows_kv = kept_example(ex("arrows"), ARROWS_SEQ, arrow)
    export(Wrap(arrow, arrows_out), xa, list(ARROWS_IN) + ["kv"], ["tok", "h", "kv_out"], {**{k: bl if k in ARROWS_SEQ else b for k in ARROWS_IN}, "tok": b, "h": b, **kept_dyn},
           out / "arrows.onnx")
''')
sub("src/export_onnx.py", '''    if bar_net is not None:                                      # traced on the largest request's newer half, on top of three kept bars
        a0 = bar_net.tf.layers[0].self_attn; kv_dims = [len(bar_net.tf.layers), a0.num_heads, a0.head_dim]
        xb = {k: v if v.ndim == 1 else v[:, v.shape[1] // 2:] for k, v in ex("bars").items()}
        xb["kv"] = np.random.default_rng(0).normal(size=(kv_dims[0], 2, len(xb["prev"]), kv_dims[1], 3, kv_dims[2])).astype(np.float32)
        export(Wrap(bar_net, bars_out), xb, list(bars.BARS_IN) + ["kv"], ["scores", "kv_out"],
               {**{k: bl if k in bars.BARS_IN[:6] else b for k in bars.BARS_IN}, "kv": {2: "b", 4: "n"}, "scores": b, "kv_out": {2: "b", 4: "n_l"}}, out / "bars.onnx")''',
    '''    if bar_net is not None:
        xb, kv_dims = kept_example(ex("bars"), BARS_SEQ, bar_net)
        export(Wrap(bar_net, bars_out), xb, list(bars.BARS_IN) + ["kv"], ["scores", "kv_out"], {**{k: bl if k in BARS_SEQ else b for k in bars.BARS_IN}, "scores": b, **kept_dyn}, out / "bars.onnx")''')
sub("src/export_onnx.py", '''                   beats_half=a.half, **({"bars_kv": kv_dims} if bar_net is not None else {})), open(out / "meta.json", "w"), indent=1)''',
    '''                   beats_half=a.half, arrows_kv=arrows_kv, **({"bars_kv": kv_dims} if bar_net is not None else {})), open(out / "meta.json", "w"), indent=1)''')
sub("src/export_onnx.py", '''from nets import drive, torch_runner, ort_runner, PLACER_IN, ARROWS_IN''', '''from nets import drive, torch_runner, ort_runner, PLACER_IN, ARROWS_IN, ARROWS_SEQ, BARS_SEQ''')

# ------------------------------------------------------------ webgen.py: any "one new item" network
sub("src/webgen.py", '''KEPT = {}            # what the bar network has read so far (bars.unread's notes; the kept work itself stays in the worker)
STEP = pathlib.Path("models/meta.json").exists() and "bars_kv" in json.load(open("models/meta.json"))   # exported as "one new bar"


def bars_unread(x):
    """A "bars" request (the whole window so far) -> its unread part, with "keep": how many bars of kept work the worker
    builds it on (0: afresh)."""
    from bars import unread
    lo, n = unread(KEPT, x)
    return {**{k: v if v.ndim == 1 else v[:, lo:] for k, v in x.items()}, "keep": np.array([n], np.int64)}''', '''KEPT = {}            # per network exported as "one new item": what it has read so far (nets.unread's notes; the kept work itself stays in the worker)
STEPS = {k[:-3] for k in json.load(open("models/meta.json")) if k.endswith("_kv")} if pathlib.Path("models/meta.json").exists() else set()


def unread_part(name, x):
    """A request to such a network (the whole window so far) -> its unread part, with "keep": how many items of kept work
    the worker builds it on (0: afresh)."""
    from nets import unread, STEPWISE
    seq, half = STEPWISE[name]; lo, n = unread(KEPT.setdefault(name, {}), x, seq, half)
    return {**{k: v[:, lo:] if k in seq else v for k, v in x.items()}, "keep": np.array([n], np.int64)}''')
sub("src/webgen.py", '''            if name == "bars" and STEP:
                x = bars_unread(x)''', '''            if name in STEPS:
                x = unread_part(name, x)''')

# ------------------------------------------------------------ web/worker.js: kept work per network
sub("web/worker.js", '''  if (name === "bars" && x.keep) {       // one new bar: what each layer made of the earlier ones (kept here) goes in, and comes back grown
    const keep = Number(x.keep[1][0]), B = x.prev[2][0];
    if (!keep) kept = new ort.Tensor("float32", new Float32Array(0), [KV[0], 2, B, KV[1], 0, KV[2]]);
    if (!kept || kept.dims[4] !== keep || kept.dims[2] !== B) throw new Error(`bars: asked to build on ${keep} kept bars of ${B} rows, holding ${kept ? kept.dims[4] + " of " + kept.dims[2] : "none"}`);
    for (const k of s.inputNames) feeds[k] = k === "kv" ? kept : new ort.Tensor(...x[k]);
    const out = await s.run(feeds);
    kept = out.kv_out;
    return [[out.scores.dims, out.scores.data]];
  }''', '''  if (x.keep) {       // "one new item" (the bar and arrow networks): what each layer made of the earlier items, kept here, goes in and comes back grown
    const keep = Number(x.keep[1][0]), B = x.prev[2][0], d = KV[name];
    if (!keep) kept[name] = new ort.Tensor("float32", new Float32Array(0), [d[0], 2, B, d[1], 0, d[2]]);
    const k0 = kept[name];
    if (!k0 || k0.dims[4] !== keep || k0.dims[2] !== B) throw new Error(`${name}: asked to build on ${keep} kept items of ${B} rows, holding ${k0 ? k0.dims[4] + " of " + k0.dims[2] : "none"}`);
    for (const k of s.inputNames) feeds[k] = k === "kv" ? k0 : new ort.Tensor(...x[k]);
    const out = await s.run(feeds);
    kept[name] = out.kv_out;
    return s.outputNames.filter((k) => k !== "kv_out").map((k) => [out[k].dims, out[k].data]);
  }''')
sub("web/worker.js", '''let kept = null, KV = null;                                    // the bar network's kept work [layers, 2, rows, heads, bars, width]; KV = meta.bars_kv [layers, heads, width]''',
    '''const kept = {}, KV = {};                                      // per network: its kept work [layers, 2, rows, heads, items, width]; KV[name] = meta[name + "_kv"] = [layers, heads, width]''')
sub("web/worker.js", '''  KV = meta.bars_kv || null;
''', '''  for (const k in meta) if (k.endsWith("_kv")) KV[k.slice(0, -3)] = meta[k];
''')

for path, s in edits.items():
    if path.endswith(".py"): compile(s, path, "exec")
if "--dry" in sys.argv: print("dry run fine:", ", ".join(edits))
else:
    for path, s in edits.items(): pathlib.Path(path).write_text(s)
    print("patched:", ", ".join(edits))
