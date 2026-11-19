"""Write everything the web page needs to run the generator inside a browser, then check on a real song that the exported
networks give the same answers as PyTorch. Exits with an error if any check fails.

  python src/export_onnx.py [--out web/models] [--half]      then  python src/vendor_web.py  (runtime + Python files)

  <out>/beats placer_front placer_back arrows dur [bars]   the networks (bars: the bar-rhythm network, when runs/meta.json names one, as "one new bar" - see bars_out) (the timing network in two halves); inputs and outputs
                      as listed in src/nets.py. Each is stored as <name>.<first 12 hex of its sha256>.onnx, so a browser
                      may cache it forever, and split into parts .onnx.0, .onnx.1, ... when larger than 24 MiB
                      (Cloudflare Pages refuses files over 25 MiB)
  <out>/rhythm.<hash>.npz   the rhythm chooser's trees as plain arrays (rhythm.load reads it without scikit-learn)
  <out>/stock.<hash>.npz    the bar-rhythm network's rhythm stock (runs/<bars>/stock.npz), listed under meta "data": the
                      worker puts it where generate.bar_rhythms looks for it
  <out>/holds.<hash>.npz    the freeze-length model's weights (runs/<hold_model>.npz), listed under meta "data" likewise
  <out>/meta.json     runs/meta.json with "rhythm" pointing at the .npz, "files": network -> {bytes, sha256, parts}, the
                      arrow model's switches, and which checkpoint files the networks came from
Earlier exports' network and tree files in <out> are deleted.
--without-bars: leave the bar-rhythm network out even when runs/meta.json names one: the site then chooses steps with the
        step-by-step rhythm chooser. In a browser the bar network made the analysis about 5 times slower (2-minute song,
        8 threads: 14 s -> 70 s before the levels show), so the public site uses this (src/deploy_web.sh); its charts
        then differ from the native generator's.
--half: after the checks below pass, store the weights of every network as 16-bit numbers (HALVED):
        half the download, arithmetic still 32-bit. Not exact - the weights lose their last digits - so the halved files are
        compared with PyTorch again, request by request, loosely (step probability within 0.01, scores within 0.05). The beat tracker
        (small0) is halved too since 11-18 (research/scratch/beats_half.py: the tempo grid identical on 99 of 100 validation songs, the
        100th 2 ms apart; the larger final0 had moved a beat on 1 song of 12, 11-16).
Runs on the CPU only.
"""
import argparse, datetime, hashlib, json, pathlib, pickle, sys, warnings
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np, torch, torch.nn.functional as F
import beats, rhythm, place3, arrows, generate
from nets import drive, torch_runner, ort_runner, PLACER_IN, ARROWS_IN, ARROWS_SEQ, BARS_SEQ
from prep import decode, logmel, read_charts
from place import beat_features, peaks, STYLES, FPS, NBEAT, MEL_MEAN, MEL_STD

PART = 24 << 20                                  # bytes per published file at most (Cloudflare Pages: 25 MiB)
SONG = "songs/Dance Music/Dance Music.ogg"
SONG_SM = "songs/Dance Music/Dance Music.sm"      # charts the generator wrote for SONG: real step times to write arrows on
HALVED = ("placer_front", "placer_back", "arrows", "dur", "bars", "fill_hear", "fill_enc", "fill_step", "beats")   # --half: these networks' weights go out as 16-bit numbers


class Wrap(torch.nn.Module):
    """A network with exactly the inputs and outputs the generator asks for (src/nets.py)."""
    def __init__(self, net, fn):
        super().__init__(); self.net, self.fn = net, fn

    def forward(self, *x):
        return self.fn(self.net, *x)


def beats_out(m, spect):
    o = m(spect)
    return torch.stack([o["beat"], o["downbeat"]], -1)


def placer_front(m, mel, beat, style=None, pack=None):
    """Placer3.forward up to where the level comes in: the same for every level, so the browser runs it once per window
    instead of once per level. Copied from place3.py; the parity check compares both halves with the whole model.
    A model with a trunk (v4: the level told only at the end) runs all of it here; style and pack go in with it."""
    if hasattr(m, "trunk"):
        return m.trunk(mel, beat, style, pack)
    x = m.proj(m.stem(((mel - MEL_MEAN) / MEL_STD).unsqueeze(1)).permute(0, 2, 1, 3).flatten(2))
    if m.use_beats:
        x = x + m.beat(beat[..., :NBEAT])
    return x + m.posf(beat[..., NBEAT:])


def placer_back(m, x, slot, style, pack, meter, lognps, told):
    """The rest of Placer3.forward, then the step probability of this chart (v4: only its small per-level top)."""
    if hasattr(m, "top"):
        return torch.sigmoid(m.top(x, slot, meter, lognps, told)[:, 0])
    c = torch.cat([m.e_slot(slot), m.e_style(style), m.e_pack(pack), m.e_meter(meter), (lognps * told).unsqueeze(-1), told.unsqueeze(-1)], -1)
    fine = (x + m.cond(c).unsqueeze(1)).transpose(1, 2)
    h = m.down(fine)
    h = m.up(m.tf((h + m.pos(h)).transpose(1, 2)).transpose(1, 2))
    return torch.sigmoid(m.head(torch.cat([fine, h], 1))[:, 0])


def publish(out, path):
    """path -> <name>.<hash>.<ext> in out, in parts if large. Returns its meta.json entry."""
    data = path.read_bytes(); sha = hashlib.sha256(data).hexdigest(); path.unlink()
    name = f"{path.stem}.{sha[:12]}{path.suffix}"
    chunks = [data[a:a + PART] for a in range(0, len(data), PART)]
    # each part named by its own contents: browsers keep files under models/ forever, so a name must never get new bytes
    parts = [name] if len(chunks) == 1 else [f"{path.stem}.{hashlib.sha256(c).hexdigest()[:12]}{path.suffix}.{k}" for k, c in enumerate(chunks)]
    for part, c in zip(parts, chunks):
        (out / part).write_bytes(c)
    return {"bytes": len(data), "sha256": sha, "parts": parts}


def kept_layers(tf, h, kv):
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


def fill_step_out(m, e, prev, ref, refsim, bef, kv):
    """The rhythm writer's writing layers as "one new half bar" (src/writer.py fill_step): the inputs of the half bars not
    read yet, and kv -> the scores of the newest, and kv grown."""
    import writer
    h, kv = kept_layers(m.tf, writer.step_in(m, e, prev, ref, refsim, bef), kv)
    return m.out(m.norm(h[:, -1])), kv


def export(net, example, names, outs, dyn, path):
    # eval() before export: the exporter puts the wrapper's training flag back afterwards, and a wrapper left in training
    # mode switches dropout on in everything inside it - which once showed up as a false mismatch
    net.eval()
    torch.onnx.export(net, tuple(torch.from_numpy(example[k]) for k in names), str(path), input_names=list(names), output_names=outs,
                      dynamic_axes=dyn, opset_version=17, dynamo=False)


def half(path):
    """Every large 32-bit weight stored as 16 bits plus a Cast back to 32 bits, which ONNX Runtime works out once when the
    file loads: half the download, the same arithmetic on slightly rounded weights."""
    import onnx
    from onnx import numpy_helper, helper
    m = onnx.load(str(path)); g = m.graph; ws = []
    for w in g.initializer:
        if w.data_type == onnx.TensorProto.FLOAT and np.prod(w.dims) >= 1024:
            ws.append(numpy_helper.from_array(numpy_helper.to_array(w).astype(np.float16), w.name + "_f16"))
            g.node.insert(0, helper.make_node("Cast", [ws[-1].name], [w.name], to=onnx.TensorProto.FLOAT))
        else:
            ws.append(w)
    del g.initializer[:]; g.initializer.extend(ws)
    onnx.save(m, str(path))


def recorded(run, log):
    """run, but every request and its answer is kept in log."""
    def r(name, x):
        out = run(name, x); log.append((name, x, out)); return out
    return r


def source(path):
    p = pathlib.Path(path)                                       # the file name only outside the repo: meta.json is published
    return {"file": p.name if p.is_absolute() else str(p), "bytes": p.stat().st_size, "modified": datetime.datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds"),
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


def sm_chart(c, meta, mel):
    """A chart of SONG_SM as generate.make hands it to the arrow writer (its arrows are not used)."""
    slot, level = min(c["slot"], 4), c["meter"]
    rows = [r for r in c["rows"] if "1" in r[2] or "2" in r[2]]
    t, b = np.array([r[0] for r in rows]), np.array([r[1] for r in rows])
    js, hs = meta["arrow_style"][str(slot)]
    return dict(t=t, beat=b, slot=slot, style=STYLES["ddr_ac"], nps=len(b) / max(t[-1] - t[0], 1.0), level=level, audio=arrows.step_audio(mel, np.round(t * FPS).astype(int)),
                pack=place3.PACK_INDEX.get(meta["pack"], 0), meter=level, seed=0, sty=(10 * js, 10 * hs, 1))


def main(a):
    warnings.filterwarnings("ignore", category=torch.jit.TracerWarning)
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    for f in out.iterdir():                                      # an earlier export's files (names change with content)
        if ".onnx" in f.name or f.suffix == ".npz":
            f.unlink()
    cpu = torch.device("cpu")                                    # never the GPU: other jobs may be using it
    meta = json.load(open("runs/meta.json"))
    if a.placer:                                                 # another timing model, to try in a browser before it goes into the settings
        meta["placer"] = a.placer
    from beat_this.inference import load_model as load_beats
    bt = load_beats(meta.get("beats", "final0"), "cpu")           # which Beat This! checkpoint (nets.torch_runner reads the same setting)
    placer, arrow = place3.load_model(meta["placer"], cpu)[0], arrows.load_model(meta["arrows"], cpu)
    if a.without_bars or meta.get("fill"):                       # (the rhythm writer replaces the bar network: not shipped)
        meta = {k: v for k, v in meta.items() if k != "bars"}
    bar_net = generate.bars_model(meta, cpu)                     # None unless the settings name a bar-rhythm network
    fill_net = None
    if meta.get("fill"):                                         # the rhythm writer (src/writer.py): three networks
        import writer
        fill_net = writer.load(meta["fill"]); fill_run = writer.torch_answers(fill_net)
    FILL = (("fill_hear", "fill_enc", "fill_step") + (("fill_sure",) if meta.get("fill_ends") == "hearing" else ())) if fill_net is not None else ()
    ship_placer = not (fill_net is not None and meta.get("fill_ends"))   # (the writer decides where charts start and end: the timing network is not shipped)
    whole = bar_net is not None or fill_net is not None          # a rhythm network runs in the whole analysis
    pack = place3.PACK_INDEX.get(meta["pack"], 0)

    def timing(wav22, mel, run):                                 # beat tracker, then the timing model for Medium level 9
        tr = drive(beats.track_steps(wav22), run)
        return tr, drive(place3.predict_steps(mel, beat_features(tr[0], tr[1], len(mel)), 2, STYLES["ddr_ac"], pack, 9), run)

    # 1. reference answers from PyTorch on a real song, every network request recorded. The first 10 seconds on their own
    #    give the networks other sizes than the whole song does (one short beat-tracker chunk, one timing window).
    base = torch_runner(cpu, placer=placer, arrow=arrow, beats=meta.get("beats", "final0"))
    if bar_net is not None:                                      # the bar network as generate.make runs it: with its earlier work kept
        import bars
        kept_run = bars.cached(bar_net)
    log = []; run = recorded(lambda name, x: kept_run(x) if name == "bars" else fill_run[name](x) if name in FILL else base(name, x), log)
    wav22, mel = decode(SONG, 22050), logmel(decode(SONG))
    songs = {"whole song": (wav22, mel), "first 10 s": (wav22[:220500], mel[:1000])}
    ref = {k: timing(*v, run) for k, v in songs.items()}
    ref_track, ref_prob = ref["whole song"]
    charts = [sm_chart(c, meta, mel) for c in sorted(read_charts(SONG_SM)[1], key=lambda c: -c["n_steps"])[:2]]   # the two busiest side
                                                                     # by side: the batch shrinks when one ends
    ref_arrows = drive(arrows.arrow_steps(charts), run)
    if whole:                                                    # the whole analysis, which is where the rhythm network runs
        ref_song = drive(generate.timing_steps(mel, wav22, "T", "A", "t.ogg", meta), run)

    # 2. export, traced on the largest request each network actually received
    ex = lambda name: max((x for n, x, _ in log if n == name), key=lambda x: sum(v.size for v in x.values()))
    b, bl = {0: "b"}, {0: "b", 1: "l"}
    export(Wrap(bt, beats_out), ex("beats"), ["spect"], ["logits"], {"spect": {1: "t"}, "logits": {1: "t"}}, out / "beats.onnx")
    if ship_placer:
        xp = ex("placer"); front_in = ["mel", "beat"] + (["style", "pack"] if hasattr(placer, "trunk") else [])
        with torch.no_grad():
            xp = dict(xp, front=placer_front(placer, *(torch.from_numpy(xp[k]) for k in front_in)).numpy())
        export(Wrap(placer, placer_front), xp, front_in, ["front"], {k: b for k in front_in + ["front"]}, out / "placer_front.onnx")
        back_in = ["front"] + list(PLACER_IN[2:])
        export(Wrap(placer, placer_back), xp, back_in, ["prob"], {k: b for k in back_in + ["prob"]}, out / "placer_back.onnx")
    def kept_example(x, seq, net):                              # a request's newer half, on top of three kept items: what the "one new item" networks are traced on
        a0 = net.tf.layers[0].self_attn; dims = [len(net.tf.layers), a0.num_heads, a0.head_dim]
        x = {k: v[:, v.shape[1] // 2:] if k in seq else v for k, v in x.items()}
        return dict(x, kv=np.random.default_rng(0).normal(size=(dims[0], 2, len(x["prev"]), dims[1], 3, dims[2])).astype(np.float32)), dims
    kept_dyn = {"kv": {2: "b", 4: "n"}, "kv_out": {2: "b", 4: "n_l"}}
    xa, arrows_kv = kept_example(ex("arrows"), ARROWS_SEQ, arrow)
    export(Wrap(arrow, arrows_out), xa, list(ARROWS_IN) + ["kv"], ["tok", "h", "kv_out"], {**{k: bl if k in ARROWS_SEQ else b for k in ARROWS_IN}, "tok": b, "h": b, **kept_dyn},
           out / "arrows.onnx")
    export(Wrap(arrow, lambda m, h, tok: m.dur_logits(h, tok)), ex("dur"), ["h", "tok"], ["logits"], {"h": b, "tok": b, "logits": b}, out / "dur.onnx")
    if bar_net is not None:
        xb, kv_dims = kept_example(ex("bars"), BARS_SEQ, bar_net)
        export(Wrap(bar_net, bars_out), xb, list(bars.BARS_IN) + ["kv"], ["scores", "kv_out"], {**{k: bl if k in BARS_SEQ else b for k in bars.BARS_IN}, "scores": b, **kept_dyn}, out / "bars.onnx")
    if fill_net is not None:                                     # the rhythm writer: hearing (once a song), the window (once per window and level), one new half bar
        export(Wrap(fill_net, lambda m, mel: m.feat.hear(mel)), ex("fill_hear"), ["mel"], ["heard"], {"mel": b, "heard": b}, out / "fill_hear.onnx")
        enc_in = ["heard", "below", "pos", "phase", "slot", "meter", "pack", "fam", "code", "pad"] + [k for k in ("tempo", "dens", "loud") if hasattr(fill_net, k)]
        export(Wrap(fill_net, writer.enc), ex("fill_enc"), enc_in, ["e"], {}, out / "fill_enc.onnx")
        xf, fill_kv = kept_example(ex("fill_step"), writer.FILL_SEQ, fill_net)
        export(Wrap(fill_net, fill_step_out), xf, list(writer.FILL_SEQ) + ["kv"], ["scores", "kv_out"], {**{k: bl for k in writer.FILL_SEQ}, "scores": b, **kept_dyn}, out / "fill_step.onnx")
        if "fill_sure" in FILL:                                  # its listening layers' step head: where charts start and end
            export(Wrap(fill_net, lambda m, heard, meter: m.feat.steps(heard, meter)), ex("fill_sure"), ["heard", "meter"], ["logits"], {"heard": b, "logits": b}, out / "fill_sure.onnx")

    # 3. the rhythm chooser's trees and the settings; every file under a name that changes with its content
    d = pickle.load(open(meta["rhythm"], "rb"))
    np.savez_compressed(out / "rhythm.npz", **rhythm.tree_arrays(d["model"]), bias=np.array([d["bias"][k] for k in range(len(d["bias"]))]))
    trees = publish(out, out / "rhythm.npz")["parts"][0]
    nets = ("beats",) + (("placer_front", "placer_back") if ship_placer else ()) + ("arrows", "dur") + (("bars",) if bar_net is not None else ()) + FILL
    files = {n: publish(out, out / f"{n}.onnx") for n in nets}
    data = {}                                                    # other files, by the path generate.py opens them at
    if fill_net is not None:                                     # the writer's rhythm stock and style tables (src/writer.py data)
        wd = f"runs/{meta['fill']}/writer.npz"; (out / "writer.npz").write_bytes(pathlib.Path(wd).read_bytes())
        data[wd] = "models/" + publish(out, out / "writer.npz")["parts"][0]
    if bar_net is not None:
        stock = f"runs/{meta['bars']}/stock.npz"; (out / "stock.npz").write_bytes(pathlib.Path(stock).read_bytes())
        data[stock] = "models/" + publish(out, out / "stock.npz")["parts"][0]
    if meta.get("hold_model"):                                   # the freeze-length model: plain arrays generate.arrow_charts opens (src/holdlen.py)
        holds = f"runs/{meta['hold_model']}.npz"; (out / "holds.npz").write_bytes(pathlib.Path(holds).read_bytes())
        data[holds] = "models/" + publish(out, out / "holds.npz")["parts"][0]
    hub = pathlib.Path(torch.hub.get_dir()) / "checkpoints" / f"beat_this-{meta.get('beats', 'final0')}.ckpt"
    def settings(halved=()):
        json.dump(dict(meta, rhythm=f"models/{trees}", files=files, data=data, arrows_flags={"use_audio": arrow.use_audio, "n_packs": arrow.n_packs, "use_ref": arrow.use_ref},
                       sources={"beats": source(hub), **({"placer": source(f"runs/{meta['placer']}/best.pt")} if ship_placer else {}), "arrows": source(f"runs/{meta['arrows']}/best.pt"),
                                "rhythm": source(meta["rhythm"]), **({"bars": source(f"runs/{meta['bars']}/best.pt")} if bar_net is not None else {}),
                                **({"fill": source(f"runs/{meta['fill']}/best.pt")} if fill_net is not None else {})},
                       halved=list(halved), arrows_kv=arrows_kv, **({"bars_kv": kv_dims} if bar_net is not None else {}),
                       **({"fill_step_kv": fill_kv} if fill_net is not None else {})), open(out / "meta.json", "w"), indent=1)
    settings()

    # 4. parity: the recorded requests answered again by ONNX Runtime, then every stage run again with ONNX Runtime alone
    ort = ort_runner(out)
    rows = []
    for name in ("beats",) + (("placer",) if ship_placer else ()) + ("arrows", "dur") + (("bars",) if bar_net is not None else ()) + FILL:
        diff = max(float(np.abs(np.asarray(o) - r).max()) for n, x, got in log if n == name for o, r in zip(ort(name, x), got))
        tol = 1e-5 if name == "placer" else 1e-3
        rows.append((f"{name}: largest output difference, {sum(n == name for n, *_ in log)} real requests", f"{diff:.2e}", diff < tol))
    for k, v in songs.items():
        (_, b0, d0), p0 = ref[k]
        if ship_placer:
            (_, b1, d1), p1 = timing(*v, ort)
            diff = float(np.abs(p1 - p0).max())
            rows.append((f"placer, {k}: step probability, Medium level 9", f"{diff:.2e}; peaks identical: {np.array_equal(peaks(p1, 0.02)[0], peaks(p0, 0.02)[0])}",
                         diff < 1e-4))                                    # it also reads the beat tracker's activations
        else:
            _, b1, d1 = drive(beats.track_steps(v[0]), ort)
        rows.append((f"beats, {k}: beat and bar-start times identical", f"{len(b0)} beats, {len(d0)} bar starts", np.array_equal(b1, b0) and np.array_equal(d1, d0)))
    got = drive(arrows.arrow_steps(charts), ort)
    if whole:                                                    # the whole analysis, twice
        # (a) the rhythm network(s) alone from ONNX Runtime, everything else as in the reference: the same song to the step.
        #     This is the exported "one new item" network with its bookkeeping, running freely on its own output.
        only = ort_runner(out); mine = ("bars",) + FILL
        song = drive(generate.timing_steps(mel, wav22, "T", "A", "t.ogg", meta), lambda name, x: only(name, x) if name in mine else run(name, x))
        levels = [c["level"] for c in song["todo"]]
        differ = sum(int((len(c["beat"]) != len(r["beat"])) or not np.array_equal(c["beat"], r["beat"])) for c, r in zip(song["todo"], ref_song["todo"]))
        same = levels == [c["level"] for c in ref_song["todo"]] and not differ
        rows.append((f"{'fill' if FILL else 'bars'}: whole analysis with the rhythm network from ONNX Runtime, levels and steps identical", f"levels {levels}; {differ} charts differ", same))
        # (b) every network from ONNX Runtime: a wiring check, not an equality. The runtimes' numbers agree to about 1e-5, and
        #     the analysis has yes/no decisions on them (which earlier bar sounds most like this one; is a moment a sure step),
        #     so one decision can fall the other way and the draws part from there - seen: one level more, the levels below it
        #     identical. A wiring error changes far more than this allows.
        def alike(song):
            x, y = ({c["level"]: len(c["t"]) for c in s["todo"]} for s in (song, ref_song)); both = sorted(set(x) & set(y))
            return (f"levels {sorted(x)} against {sorted(y)}; shared levels' steps {[x[l] for l in both]} against {[y[l] for l in both]}",
                    len(both) >= 0.75 * max(len(x), len(y)) and all(abs(x[l] / y[l] - 1) <= 0.1 for l in both))
        rows.append(("whole analysis with every network from ONNX Runtime: three quarters of the levels shared, their step counts within 10%",
                     *alike(drive(generate.timing_steps(mel, wav22, "T", "A", "t.ogg", meta), ort))))
    for c, r, g in zip(charts, ref_arrows, got):
        bad = sum(x != y for x, y in zip(r, g)) + abs(len(r) - len(g))
        rows.append((f"arrows+dur: chart written, level {c['level']}, seed 0", f"{bad} of {len(r)} steps differ", bad == 0))
    # rhythm chooser: real rows from deciding one level with scikit-learn, then the numpy trees on the same rows and decisions
    sk, net = d["model"].decision_function, rhythm.load(out / trees)[0]
    idx, st = peaks(ref_prob, 0.02)
    X, off, bpos = rhythm.fixed(ref_prob, idx, st, ref_track[1], ref_track[2], mel, 2, 9, STYLES["ddr_ac"])
    if X.shape[1] + rhythm.NDYN != d["model"].n_features_in_:       # rhythm.py changed since the chooser was saved
        rows.append(("rhythm: rhythm.py makes the inputs the saved chooser takes", f"{meta['rhythm']} takes {d['model'].n_features_in_}, "
                     f"rhythm.py makes {X.shape[1] + rhythm.NDYN}", False))
    else:
        seen = []; spy = lambda x: (seen.append(x.copy()), sk(x))[1]
        picks = [rhythm.decode(f, X, off, bpos, idx, len(ref_prob), np.linspace(-1.5, 1.5, 9))[0] for f in (spy, net)]
        seen = np.concatenate(seen); diff = float(np.abs(net(seen) - sk(seen)).max())
        rows.append((f"rhythm: numpy trees vs scikit-learn, {len(seen)} real rows", f"{diff:.1e}; decisions identical: {np.array_equal(*picks)}",
                     diff < 1e-9 and np.array_equal(*picks)))

    if a.half and all(ok for *_, ok in rows):                    # 5. the same files with 16-bit weights, against PyTorch's answers again
        for n in [n for n in HALVED if n in files]:
            f = out / f"{n}.onnx"; f.write_bytes(b"".join((out / q).read_bytes() for q in files[n]["parts"]))
            for q in files[n]["parts"]:
                (out / q).unlink()
            half(f); files[n] = publish(out, f)
        settings(HALVED); ort = ort_runner(out)
        for name in (("placer",) if ship_placer else ()) + ("arrows", "dur") + (("bars",) if bar_net is not None else ()) + tuple(x for x in FILL if x in HALVED):
            diff = max(float(np.abs(np.asarray(o) - r).max()) for n, x, got in log if n == name for o, r in zip(ort(name, x), got))
            rows.append((f"16-bit weights, {name}: largest output difference from PyTorch, the same requests", f"{diff:.2e}", diff < (0.01 if name == "placer" else 0.05)))
        # No whole free-running analysis here: a rounding flip changes every later random draw, and the generator's own
        # seed-to-seed scatter (level step counts 20-35% apart) is wider than any rule that could catch damage. Whether
        # 16-bit charts are as good is a whole-pipeline question (NOTEBOOK, "Half-size weights, the fair test").
    w = max(len(r[0]) for r in rows)
    print("\nparity on", SONG)
    for what, val, ok in rows:
        print(f"  {'ok  ' if ok else 'FAIL'}  {what:{w}s}  {val}")
    print("\nfiles in", out)
    for f in sorted(out.iterdir()):
        print(f"  {f.name:30s} {f.stat().st_size / 1e6:7.2f} MB")
    if not all(ok for *_, ok in rows):
        sys.exit("export_onnx.py: the exported networks do not match PyTorch (see FAIL above)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="web/models")
    ap.add_argument("--without-bars", action="store_true", help="leave out the bar-rhythm network: the site uses the rhythm chooser (5x faster in a browser)")
    ap.add_argument("--placer", help="this timing model instead of runs/meta.json's (written into the exported meta.json)")
    ap.add_argument("--half", action="store_true", help="weights of every network but the beat tracker in 16 bits: half the download, answers very slightly different (see above)")
    main(ap.parse_args())
