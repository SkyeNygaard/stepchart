"""Write everything the web page needs to run the generator inside a browser, then check on a real song that the exported
networks give the same answers as PyTorch. Exits with an error if any check fails.

  python src/export_onnx.py [--out web/models] [--half]      then  python src/vendor_web.py  (runtime + Python files)
  python src/export_onnx.py --meta runs/meta_f9t_before_f10d.json --as f9t --half      another method beside the site's own:
                      the same from that settings file, written as <out>/meta.f9t.json (src/site_methods.py then lists it
                      for the page's method picker). Networks two methods share come out under the same name: one file.

  <out>/beats arrows dur fill_hear fill_enc fill_step [fill_sure]   the networks (the rhythm writer's as src/writer.py lists
                      them; fill_step and arrows as "one new item"); inputs and outputs as listed in src/nets.py. Each is
                      stored as <name>.<first 12 hex of its sha256>.onnx, so a browser may cache it forever, and split
                      into parts .onnx.0, .onnx.1, ... when larger than 24 MiB (Cloudflare Pages refuses files over 25 MiB)
  <out>/writer.<hash>.npz   the rhythm writer's stock and style tables (runs/<fill>/writer.npz), listed under meta "data":
                      the worker puts it where src/writer.py looks for it
  <out>/holds.<hash>.npz    the freeze-length model's weights (runs/<hold_model>.npz), listed under meta "data" likewise
  <out>/meta.json     runs/meta.json with "files": network -> {bytes, sha256, parts}, the arrow model's switches, and which
                      checkpoint files the networks came from
Earlier exports' network and data files in <out> are deleted, except those another method's meta*.json there still lists.
--half: after the checks below pass, store the weights of every network as 16-bit numbers (HALVED):
        half the download, arithmetic still 32-bit. Not exact - the weights lose their last digits - so the halved files are
        compared with PyTorch again, request by request, loosely (scores within 0.05). The beat tracker
        (small0) is halved too since 11-18 (research/scratch/beats_half.py: the tempo grid identical on 99 of 100 validation songs, the
        100th 2 ms apart; the larger final0 had moved a beat on 1 song of 12, 11-16).
Runs on the CPU only.
"""
import argparse, datetime, hashlib, json, pathlib, sys, warnings
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np, torch, torch.nn.functional as F
import beats, arrows, generate, writer
from nets import drive, torch_runner, ort_runner, ARROWS_IN, ARROWS_SEQ
from prep import decode, logmel, read_charts
from place import STYLES, FPS
from place3 import PACK_INDEX

PART = 24 << 20                                  # bytes per published file at most (Cloudflare Pages: 25 MiB)
SONG = "songs/Dance Music/Dance Music.ogg"
SONG_SM = "songs/Dance Music/Dance Music.sm"      # charts the generator wrote for SONG: real step times to write arrows on
HALVED = ("arrows", "dur", "fill_hear", "fill_enc", "fill_step", "beats")   # --half: these networks' weights go out as 16-bit numbers


class Wrap(torch.nn.Module):
    """A network with exactly the inputs and outputs the generator asks for (src/nets.py)."""
    def __init__(self, net, fn):
        super().__init__(); self.net, self.fn = net, fn

    def forward(self, *x):
        return self.fn(self.net, *x)


def beats_out(m, spect):
    o = m(spect)
    return torch.stack([o["beat"], o["downbeat"]], -1)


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
                pack=PACK_INDEX.get(meta["pack"], 0), meter=level, seed=0, sty=(10 * js, 10 * hs, 1))


def main(a):
    warnings.filterwarnings("ignore", category=torch.jit.TracerWarning)
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    mfile = f"meta.{a.name}.json" if a.name else "meta.json"      # the settings file written: the site's own, or one more method's
    others = [json.loads(f.read_text()) for f in out.glob("meta*.json") if f.name != mfile]
    keep = ({p for m in others for x in m.get("files", {}).values() for p in x["parts"]}     # files the other methods' settings list:
            | {pathlib.Path(u).name for m in others for u in m.get("data", {}).values()})   # never deleted here
    for f in out.iterdir():                                      # an earlier export's files (names change with content)
        if (".onnx" in f.name or f.suffix == ".npz") and f.name not in keep:
            f.unlink()
    cpu = torch.device("cpu")                                    # never the GPU: other jobs may be using it
    meta = json.load(open(a.meta))
    from beat_this.inference import load_model as load_beats
    bt = load_beats(meta.get("beats", "final0"), "cpu")           # which Beat This! checkpoint (nets.torch_runner reads the same setting)
    arrow = arrows.load_model(meta["arrows"], cpu)
    fill_net = writer.load(meta["fill"]); fill_run = writer.torch_answers(fill_net)     # the rhythm writer (src/writer.py)
    FILL = ("fill_hear", "fill_enc", "fill_step") + (("fill_sure",) if meta.get("fill_ends") != "song" else ())

    # 1. reference answers from PyTorch on a real song, every network request recorded. The first 10 seconds on their own
    #    give the networks other sizes than the whole song does (one short beat-tracker chunk).
    base = torch_runner(cpu, arrow, beats=meta.get("beats", "final0"))
    log = []; run = recorded(lambda name, x: fill_run[name](x) if name in FILL else base(name, x), log)
    wav22, mel = decode(SONG, 22050), logmel(decode(SONG))
    songs = {"whole song": (wav22, mel), "first 10 s": (wav22[:220500], mel[:1000])}
    ref = {k: drive(beats.track_steps(v[0]), run) for k, v in songs.items()}
    charts = [sm_chart(c, meta, mel) for c in sorted(read_charts(SONG_SM)[1], key=lambda c: -c["n_steps"])[:2]]   # the two busiest side
                                                                     # by side: the batch shrinks when one ends
    ref_arrows = drive(arrows.arrow_steps(charts), run)
    ref_song = drive(generate.timing_steps(mel, wav22, "T", "A", "t.ogg", meta), run)     # the whole analysis, where the rhythm writer runs

    # 2. export, traced on the largest request each network actually received
    ex = lambda name: max((x for n, x, _ in log if n == name), key=lambda x: sum(v.size for v in x.values()))
    b, bl = {0: "b"}, {0: "b", 1: "l"}
    export(Wrap(bt, beats_out), ex("beats"), ["spect"], ["logits"], {"spect": {1: "t"}, "logits": {1: "t"}}, out / "beats.onnx")
    def kept_example(x, seq, net):                              # a request's newer half, on top of three kept items: what the "one new item" networks are traced on
        a0 = net.tf.layers[0].self_attn; dims = [len(net.tf.layers), a0.num_heads, a0.head_dim]
        x = {k: v[:, v.shape[1] // 2:] if k in seq else v for k, v in x.items()}
        return dict(x, kv=np.random.default_rng(0).normal(size=(dims[0], 2, len(x["prev"]), dims[1], 3, dims[2])).astype(np.float32)), dims
    kept_dyn = {"kv": {2: "b", 4: "n"}, "kv_out": {2: "b", 4: "n_l"}}
    xa, arrows_kv = kept_example(ex("arrows"), ARROWS_SEQ, arrow)
    export(Wrap(arrow, arrows_out), xa, list(ARROWS_IN) + ["kv"], ["tok", "h", "kv_out"], {**{k: bl if k in ARROWS_SEQ else b for k in ARROWS_IN}, "tok": b, "h": b, **kept_dyn},
           out / "arrows.onnx")
    export(Wrap(arrow, lambda m, h, tok: m.dur_logits(h, tok)), ex("dur"), ["h", "tok"], ["logits"], {"h": b, "tok": b, "logits": b}, out / "dur.onnx")
    # the rhythm writer: hearing (once a song), the window (once per window and level), one new half bar
    export(Wrap(fill_net, lambda m, mel: m.feat.hear(mel)), ex("fill_hear"), ["mel"], ["heard"], {"mel": b, "heard": b}, out / "fill_hear.onnx")
    enc_in = ["heard", "below", "pos", "phase", "slot", "meter", "pack", "fam", "code", "pad"] + [k for k in ("tempo", "dens", "peak", "quiet", "beat", "loud", "end", "fine") if hasattr(fill_net, k)]
    export(Wrap(fill_net, lambda m, *a: writer.enc(m, *a[:10], **dict(zip(enc_in[10:], a[10:])))), ex("fill_enc"), enc_in, ["e"], {}, out / "fill_enc.onnx")      # the told numbers by name
    xf, fill_kv = kept_example(ex("fill_step"), writer.FILL_SEQ, fill_net)
    export(Wrap(fill_net, fill_step_out), xf, list(writer.FILL_SEQ) + ["kv"], ["scores", "kv_out"], {**{k: bl for k in writer.FILL_SEQ}, "scores": b, **kept_dyn}, out / "fill_step.onnx")
    if "fill_sure" in FILL:                                      # its listening layers' step head: where charts start and end
        export(Wrap(fill_net, lambda m, heard, meter: m.feat.steps(heard, meter)), ex("fill_sure"), ["heard", "meter"], ["logits"], {"heard": b, "logits": b}, out / "fill_sure.onnx")

    # 3. the settings; every file under a name that changes with its content
    nets = ("beats", "arrows", "dur") + FILL
    files = {n: publish(out, out / f"{n}.onnx") for n in nets}
    data = {}                                                    # other files, by the path generate.py opens them at
    wd = f"runs/{meta['fill']}/writer.npz"; (out / "writer.npz").write_bytes(pathlib.Path(wd).read_bytes())     # the writer's rhythm stock and style tables
    data[wd] = "models/" + publish(out, out / "writer.npz")["parts"][0]
    if meta.get("hold_model"):                                   # the freeze-length model: plain arrays generate.arrow_charts opens (src/holdlen.py)
        holds = f"runs/{meta['hold_model']}.npz"; (out / "holds.npz").write_bytes(pathlib.Path(holds).read_bytes())
        data[holds] = "models/" + publish(out, out / "holds.npz")["parts"][0]
    hub = pathlib.Path(torch.hub.get_dir()) / "checkpoints" / f"beat_this-{meta.get('beats', 'final0')}.ckpt"
    def settings(halved=()):
        json.dump(dict(meta, files=files, data=data, arrows_flags={"use_audio": arrow.use_audio, "n_packs": arrow.n_packs, "use_ref": arrow.use_ref},
                       sources={"beats": source(hub), "arrows": source(f"runs/{meta['arrows']}/best.pt"), "fill": source(f"runs/{meta['fill']}/best.pt")},
                       halved=list(halved), arrows_kv=arrows_kv, fill_step_kv=fill_kv), open(out / mfile, "w"), indent=1)
    settings()

    # 4. parity: the recorded requests answered again by ONNX Runtime, then every stage run again with ONNX Runtime alone
    ort = ort_runner(out, mfile)
    rows = []
    for name in ("beats", "arrows", "dur") + FILL:
        diff = max(float(np.abs(np.asarray(o) - r).max()) for n, x, got in log if n == name for o, r in zip(ort(name, x), got))
        rows.append((f"{name}: largest output difference, {sum(n == name for n, *_ in log)} real requests", f"{diff:.2e}", diff < 1e-3))
    for k, v in songs.items():
        _, b0, d0 = ref[k]
        _, b1, d1 = drive(beats.track_steps(v[0]), ort)
        rows.append((f"beats, {k}: beat and bar-start times identical", f"{len(b0)} beats, {len(d0)} bar starts", np.array_equal(b1, b0) and np.array_equal(d1, d0)))
    got = drive(arrows.arrow_steps(charts), ort)
    # the whole analysis, twice
    # (a) the rhythm writer alone from ONNX Runtime, everything else as in the reference: the same song to the step.
    #     This is the exported "one new item" network with its bookkeeping, running freely on its own output.
    only = ort_runner(out, mfile)
    song = drive(generate.timing_steps(mel, wav22, "T", "A", "t.ogg", meta), lambda name, x: only(name, x) if name in FILL else run(name, x))
    levels = [c["level"] for c in song["todo"]]
    differ = sum(int((len(c["beat"]) != len(r["beat"])) or not np.array_equal(c["beat"], r["beat"])) for c, r in zip(song["todo"], ref_song["todo"]))
    same = levels == [c["level"] for c in ref_song["todo"]] and not differ
    rows.append(("fill: whole analysis with the rhythm writer from ONNX Runtime, levels and steps identical", f"levels {levels}; {differ} charts differ", same))
    # (b) every network from ONNX Runtime: a wiring check, not an equality. The runtimes' numbers agree to about 1e-5, and
    #     the analysis has yes/no decisions on them (which earlier half bar sounds most like this one; is a moment a sure
    #     step), so one decision can fall the other way and the draws part from there - seen: one level more, the levels
    #     below it identical. A wiring error changes far more than this allows.
    def alike(song):
        x, y = ({c["level"]: len(c["t"]) for c in s["todo"]} for s in (song, ref_song)); both = sorted(set(x) & set(y))
        return (f"levels {sorted(x)} against {sorted(y)}; shared levels' steps {[x[l] for l in both]} against {[y[l] for l in both]}",
                len(both) >= 0.75 * max(len(x), len(y)) and all(abs(x[l] / y[l] - 1) <= 0.1 for l in both))
    rows.append(("whole analysis with every network from ONNX Runtime: three quarters of the levels shared, their step counts within 10%",
                 *alike(drive(generate.timing_steps(mel, wav22, "T", "A", "t.ogg", meta), ort))))
    for c, r, g in zip(charts, ref_arrows, got):
        bad = sum(x != y for x, y in zip(r, g)) + abs(len(r) - len(g))
        rows.append((f"arrows+dur: chart written, level {c['level']}, seed 0", f"{bad} of {len(r)} steps differ", bad == 0))
    if a.half and all(ok for *_, ok in rows):                    # 5. the same files with 16-bit weights, against PyTorch's answers again
        for n in [n for n in HALVED if n in files]:
            f = out / f"{n}.onnx"; f.write_bytes(b"".join((out / q).read_bytes() for q in files[n]["parts"]))
            for q in set(files[n]["parts"]) - keep:               # (a part another method lists stays)
                (out / q).unlink()
            half(f); files[n] = publish(out, f)
        settings(HALVED); ort = ort_runner(out, mfile)
        for name in ("arrows", "dur") + tuple(x for x in FILL if x in HALVED):
            diff = max(float(np.abs(np.asarray(o) - r).max()) for n, x, got in log if n == name for o, r in zip(ort(name, x), got))
            rows.append((f"16-bit weights, {name}: largest output difference from PyTorch, the same requests", f"{diff:.2e}", diff < 0.05))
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
    ap.add_argument("--meta", default="runs/meta.json", help="the settings to export (which networks, and every dial)")
    ap.add_argument("--as", dest="name", help="write <out>/meta.<name>.json, a method beside the site's own, instead of <out>/meta.json")
    ap.add_argument("--half", action="store_true", help="weights of every network but the beat tracker in 16 bits: half the download, answers very slightly different (see above)")
    main(ap.parse_args())
