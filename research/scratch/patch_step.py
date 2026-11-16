"""Move the "one new half bar" rhythm network from the scratch site into the real code: bars.py (the bookkeeping, shared
with cached), nets.py (ONNX Runtime on this machine), export_onnx.py (the export and its equality checks), webgen.py and
web/worker.js (the browser). Every new file content is compiled before anything is written."""
import pathlib, sys
edits = {}
def sub(path, old, new, count=1):
    s = edits.get(path) or pathlib.Path(path).read_text(); assert s.count(old) >= 1, (path, old[:70]); edits[path] = s.replace(old, new, count)

# ---- bars.py: the rule for what is still unread, in one place
sub("src/bars.py", '''def cached(model):''', '''def unread(st, x):
    """Bookkeeping for a bar network that keeps its earlier work (cached below; the exported "one new bar" network in
    nets.ort_runner and in the browser). x: a "bars" request, the whole window so far. -> (lo, n): the network still has
    to read x[:, lo:], on top of n kept bars (0: start afresh). One bar added to the rows of the call before: only that
    bar; a window that slid: its newer half, afresh; anything else (new charts, drafts swapped): all of it.
    st: a dict kept by the caller between calls."""
    B, L = x["prev"].shape; n = st.get("n", -1); who = np.stack([x[k] for k in BARS_IN[6:]])
    same = st.get("B") == B and np.array_equal(who, st["who"])
    if same and n < L and np.array_equal(x["prev"][:, L - 1 - n:L - 1], st["prev"]):
        lo = L - 1
    else:
        n = 0; lo = L - max(L // 2, 1) if same and L > 1 else 0   # the window slid: its newer half; anything else: all of it
    st.update(B=B, who=who, n=n + L - lo, prev=x["prev"][:, lo - n:].copy())
    return lo, n


def cached(model):''')
sub("src/bars.py", '''        B, L = x["prev"].shape; n = st.get("n", -1); who = np.stack([x[k] for k in BARS_IN[6:]])
        same = st.get("B") == B and np.array_equal(who, st["who"])
        if same and n < L and np.array_equal(x["prev"][:, L - 1 - n:L - 1], st["prev"]):
            lo = L - 1
        else:
            st.update(kv=[None] * len(model.tf.layers)); n = 0
            lo = L - max(L // 2, 1) if same and L > 1 else 0      # the window slid: its newer half; anything else: all of it
''', '''        B = len(x["prev"]); lo, n = unread(st, x)
        if not n:
            kv[:] = [None] * len(kv)
''')
sub("src/bars.py", '''    H, st = model.tf.layers[0].self_attn.num_heads, {}
''', '''    H, st, kv = model.tf.layers[0].self_attn.num_heads, {}, [None] * len(model.tf.layers)
''')
sub("src/bars.py", '''                if st["kv"][i] is not None:
                    k, v = torch.cat([st["kv"][i][0], k], 2), torch.cat([st["kv"][i][1], v], 2)
                st["kv"][i] = (k, v)''', '''                if kv[i] is not None:
                    k, v = torch.cat([kv[i][0], k], 2), torch.cat([kv[i][1], v], 2)
                kv[i] = (k, v)''')
sub("src/bars.py", '''        st.update(B=B, who=who, n=n + m, prev=x["prev"][:, L - (n + m):])
        return [out.float().numpy()]''', '''        return [out.float().numpy()]''')

# ---- nets.py: the exported step network on this machine
sub("src/nets.py", '''    import json, onnxruntime as ort
    files, sess = json.load(open(f"{model_dir}/meta.json"))["files"], {}
''', '''    import json, onnxruntime as ort
    meta = json.load(open(f"{model_dir}/meta.json")); files, sess, kept = meta["files"], {}, {}
''')
sub("src/nets.py", '''        if name == "placer":
            return call("placer_back", dict(x, front=call("placer_front", x)[0]))
        return call(name, x)
    return run''', '''        if name == "placer":
            return call("placer_back", dict(x, front=call("placer_front", x)[0]))
        if name == "bars" and "bars_kv" in meta:               # exported as "one new bar": what each layer made of the earlier
            from bars import unread                             # bars goes in with the unread part, and comes back grown
            lo, n = unread(kept, x); layers, heads, width = meta["bars_kv"]
            if not n:
                kept["kv"] = np.zeros((layers, 2, len(x["prev"]), heads, 0, width), np.float32)
            scores, kept["kv"] = call("bars", {**{k: v if v.ndim == 1 else v[:, lo:] for k, v in x.items()}, "kv": kept["kv"]})
            return [scores]
        return call(name, x)
    return run''')
sub("src/nets.py", '''  dur     h [B, 256], tok [B] int64                            -> logits [B, 4, 40]  (hold lengths per panel)''', '''  dur     h [B, 256], tok [B] int64                            -> logits [B, 4, 40]  (hold lengths per panel)
  bars    bars.BARS_IN: the whole window so far -> scores [B, V] for the newest bar. PyTorch answers through bars.cached;
          exported as "one new bar": the same inputs for the unread part only, plus kv [layers, 2, B, heads, kept bars,
          width] -> scores, kv_out (bars.unread says which part is unread; the caller keeps kv between calls)''')

# ---- export_onnx.py: export the step network, with the kept-work PyTorch path as the reference
sub("src/export_onnx.py", '''def bars_out(m, feat, prev, ref, refsim, pos, phase, slot, meter, pack, fam, code):
    """bars.build's forward with the encoder written out (Encoder) and the scores of the newest bar only - the only ones the
    generator reads, and the 4096-wide output layer is the costliest part to run for every bar. Copied from src/bars.py;
    the parity check compares it with the real model."""
    x = m.feat(feat) + m.prev(prev) + m.ref(ref) + m.refsim(refsim) + m.pos(pos) + m.phase(phase)
    x = x + (m.slot(slot) + m.meter(meter) + m.pack(pack) + m.fam(fam) + m.code(code)).unsqueeze(1)
    L = x.shape[1]; mask = torch.triu(torch.full((L, L), float("-inf")), 1)
    return m.out(m.norm(Encoder(m.tf)(x, mask)[:, -1]))
''', '''def bars_out(m, feat, prev, ref, refsim, pos, phase, slot, meter, pack, fam, code, kv):
    """The bar network as "one new bar" (bars.cached's arithmetic, written out): the inputs for the bars not read yet,
    and kv [layers, 2, B, heads, kept bars, width], what each layer made of the bars read before (its keys and values;
    none kept: that axis has length 0). -> the scores of the newest bar, and kv grown by the new bars. Read whole, the
    network re-read up to 128 half bars for every half bar written: 41 ms a call in a browser against 4."""
    h = m.feat(feat) + m.prev(prev) + m.ref(ref) + m.refsim(refsim) + m.pos(pos) + m.phase(phase)
    h = h + (m.slot(slot) + m.meter(meter) + m.pack(pack) + m.fam(fam) + m.code(code)).unsqueeze(1)
    new, n = h.shape[1], kv.shape[4]
    see = torch.arange(n + new).unsqueeze(0) <= torch.arange(new).unsqueeze(1) + n     # a new bar sees every kept bar and the new ones up to itself
    mask = torch.zeros(new, n + new).masked_fill(~see, float("-inf")); grown = []
    for i, l in enumerate(m.tf.layers):
        a = l.self_attn
        q, k, v = F.linear(l.norm1(h), a.in_proj_weight, a.in_proj_bias).unflatten(-1, (3, a.num_heads, a.head_dim)).permute(2, 0, 3, 1, 4)
        k, v = torch.cat([kv[i, 0], k], 2), torch.cat([kv[i, 1], v], 2); grown.append(torch.stack([k, v]))
        h = h + a.out_proj((torch.softmax(q @ k.transpose(-1, -2) * a.head_dim ** -0.5 + mask, -1) @ v).transpose(1, 2).flatten(2))
        h = h + l.linear2(l.activation(l.linear1(l.norm2(h))))
    return m.out(m.norm(h[:, -1])), torch.stack(grown)
''')
sub("src/export_onnx.py", '''    log = []; run = recorded(torch_runner(cpu, placer=placer, arrow=arrow, bars=bar_net), log)''', '''    base = torch_runner(cpu, placer=placer, arrow=arrow)
    if bar_net is not None:                                      # the bar network as generate.make runs it: with its earlier work kept
        import bars
        kept_run = bars.cached(bar_net)
    log = []; run = recorded(lambda name, x: kept_run(x) if name == "bars" else base(name, x), log)''')
sub("src/export_onnx.py", '''    if bar_net is not None:
        import bars
        export(Wrap(bar_net, bars_out), ex("bars"), bars.BARS_IN, ["scores"], {**{k: bl if k in bars.BARS_IN[:6] else b for k in bars.BARS_IN}, "scores": b},
               out / "bars.onnx")''', '''    if bar_net is not None:                                      # traced on the largest request's newer half, on top of three kept bars
        a0 = bar_net.tf.layers[0].self_attn; kv_dims = [len(bar_net.tf.layers), a0.num_heads, a0.head_dim]
        xb = {k: v if v.ndim == 1 else v[:, v.shape[1] // 2:] for k, v in ex("bars").items()}
        xb["kv"] = np.random.default_rng(0).normal(size=(kv_dims[0], 2, len(xb["prev"]), kv_dims[1], 3, kv_dims[2])).astype(np.float32)
        export(Wrap(bar_net, bars_out), xb, list(bars.BARS_IN) + ["kv"], ["scores", "kv_out"],
               {**{k: bl if k in bars.BARS_IN[:6] else b for k in bars.BARS_IN}, "kv": {2: "b", 4: "n"}, "scores": b, "kv_out": {2: "b", 4: "n_l"}}, out / "bars.onnx")''')
sub("src/export_onnx.py", '''                   beats_half=a.half), open(out / "meta.json", "w"), indent=1)''', '''                   beats_half=a.half, **({"bars_kv": kv_dims} if bar_net is not None else {})), open(out / "meta.json", "w"), indent=1)''')
sub("src/export_onnx.py", '''  <out>/beats placer_front placer_back arrows dur [bars]   the networks (bars: the bar-rhythm network, when runs/meta.json names one) (the timing network in two halves); inputs and outputs''', '''  <out>/beats placer_front placer_back arrows dur [bars]   the networks (bars: the bar-rhythm network, when runs/meta.json names one, as "one new bar" - see bars_out) (the timing network in two halves); inputs and outputs''')

# ---- webgen.py: only the unread part of a "bars" request crosses to the worker
sub("src/webgen.py", '''async def drive(gen, run, clock, on_request=lambda name, x: None):''', '''KEPT = {}            # what the bar network has read so far (bars.unread's notes; the kept work itself stays in the worker)
STEP = pathlib.Path("models/meta.json").exists() and "bars_kv" in json.load(open("models/meta.json"))   # exported as "one new bar"


def bars_unread(x):
    """A "bars" request (the whole window so far) -> its unread part, with "keep": how many bars of kept work the worker
    builds it on (0: afresh)."""
    from bars import unread
    lo, n = unread(KEPT, x)
    return {**{k: v if v.ndim == 1 else v[:, lo:] for k, v in x.items()}, "keep": np.array([n], np.int64)}


async def drive(gen, run, clock, on_request=lambda name, x: None):''')
sub("src/webgen.py", '''            on_request(name, x)
            out = await run(name, to_js(''', '''            on_request(name, x)
            if name == "bars" and STEP:
                x = bars_unread(x)
            out = await run(name, to_js(''')
sub("src/webgen.py", '''    SONG.clear()
    clock, t0 = {}, time.perf_counter()''', '''    SONG.clear(); KEPT.clear()
    clock, t0 = {}, time.perf_counter()''')

# ---- web/worker.js: the kept work stays in the worker
sub("web/worker.js", '''  const s = sessions[name], feeds = {};
  for (const k of s.inputNames) feeds[k] = x[k] instanceof ort.Tensor ? x[k] : new ort.Tensor(...x[k]);''', '''  const s = sessions[name], feeds = {};
  if (name === "bars" && x.keep) {       // one new bar: what each layer made of the earlier ones (kept here) goes in, and comes back grown
    const keep = Number(x.keep[1][0]), B = x.prev[2][0];
    if (!keep) kept = new ort.Tensor("float32", new Float32Array(0), [KV[0], 2, B, KV[1], 0, KV[2]]);
    if (!kept || kept.dims[4] !== keep || kept.dims[2] !== B) throw new Error(`bars: asked to build on ${keep} kept bars of ${B} rows, holding ${kept ? kept.dims[4] + " of " + kept.dims[2] : "none"}`);
    for (const k of s.inputNames) feeds[k] = k === "kv" ? kept : new ort.Tensor(...x[k]);
    const out = await s.run(feeds);
    kept = out.kv_out;
    return [[out.scores.dims, out.scores.data]];
  }
  for (const k of s.inputNames) feeds[k] = x[k] instanceof ort.Tensor ? x[k] : new ort.Tensor(...x[k]);''')
sub("web/worker.js", '''let fronts = [];                                               // [{mel, beat, front}] of the song being analysed''', '''let fronts = [];                                               // [{mel, beat, front}] of the song being analysed
let kept = null, KV = null;                                    // the bar network's kept work [layers, 2, rows, heads, bars, width]; KV = meta.bars_kv [layers, heads, width]''')
sub("web/worker.js", '''  const [webgen] = await Promise.all([loadPython(files, meta), loadNetworks(meta)]);''', '''  KV = meta.bars_kv || null;
  const [webgen] = await Promise.all([loadPython(files, meta), loadNetworks(meta)]);''')

# ---- bars.py: the scaled features of a chart are made once, not again for every bar written
sub("src/bars.py", """    f = r["feats"].astype(np.float32) * np.array([1 / 3, 1 / 2, 1], np.float32)
    nxt = np.concatenate([f[1:], np.zeros_like(f[:1])])
    if "twin" not in r:""", """    if "_f" in r:                                               # made once per chart by rhythm_steps
        f, nxt = r["_f"]
    else:
        f = r["feats"].astype(np.float32) * np.array([1 / 3, 1 / 2, 1], np.float32)
        nxt = np.concatenate([f[1:], np.zeros_like(f[:1])])
    if "twin" not in r:""")
sub("src/bars.py", """    tail = np.zeros(len(charts), int); lastpos = np.full(len(charts), -99)        # the fast run each chart is in, and where its last step was
    for i in range(max(n, default=0)):""", """    tail = np.zeros(len(charts), int); lastpos = np.full(len(charts), -99)        # the fast run each chart is in, and where its last step was
    for c in charts:                                            # inputs() made these again for every bar written: a third of this
        f = c["feats"].astype(np.float32) * np.array([1 / 3, 1 / 2, 1], np.float32)    # function's time, and more in a browser
        c["_f"] = (f, np.concatenate([f[1:], np.zeros_like(f[:1])]))
    for i in range(max(n, default=0)):""")
# ---- export_onnx.py: the beat tracker named in the settings
sub("src/export_onnx.py", """    bt = load_beats("final0", "cpu")""", """    bt = load_beats(meta.get("beats", "final0"), "cpu")           # which Beat This! checkpoint (nets.torch_runner reads the same setting)""")
sub("src/export_onnx.py", '    hub = pathlib.Path(torch.hub.get_dir()) / "checkpoints" / "beat_this-final0.ckpt"', '    hub = pathlib.Path(torch.hub.get_dir()) / "checkpoints" / f"beat_this-{meta.get(\'beats\', \'final0\')}.ckpt"')

for path, s in edits.items():
    if path.endswith(".py"): compile(s, path, "exec")
for path, s in edits.items(): pathlib.Path(path).write_text(s)
print("patched:", ", ".join(edits))
