"""Micro-benchmark for the browser: the half-bar rhythm network as "one new half bar" - it takes what each layer made of
the earlier half bars (keys and values, one tensor) and returns the scores for the newest plus the grown tensor.
  python bars_step.py <out.onnx>      exports it, checks it against the whole-window model, times it here (ONNX Runtime, CPU)"""
import sys, time, json, numpy as np, torch, torch.nn.functional as F
sys.path.insert(0, "src")
import bars, generate
meta = json.load(open("runs/meta.json")); m = generate.bars_model(meta, torch.device("cpu")).eval(); L0 = m.tf.layers[0].self_attn; H, dh, NL = L0.num_heads, L0.head_dim, len(m.tf.layers)
class Step(torch.nn.Module):
    def __init__(self, m): super().__init__(); self.m = m
    def forward(self, feat, prev, ref, refsim, pos, phase, slot, meter, pack, fam, code, kv):
        m = self.m
        h = m.feat(feat) + m.prev(prev) + m.ref(ref) + m.refsim(refsim) + m.pos(pos) + m.phase(phase)
        h = h + (m.slot(slot) + m.meter(meter) + m.pack(pack) + m.fam(fam) + m.code(code)).unsqueeze(1)
        mm, n = h.shape[1], kv.shape[4]
        see = torch.arange(n + mm).unsqueeze(0) <= torch.arange(mm).unsqueeze(1) + n          # a new half bar sees every kept one and the new ones up to itself
        mask = torch.zeros(mm, n + mm).masked_fill(~see, float("-inf")); outs = []
        for i, l in enumerate(m.tf.layers):
            a = l.self_attn
            q, k, v = F.linear(l.norm1(h), a.in_proj_weight, a.in_proj_bias).unflatten(-1, (3, a.num_heads, a.head_dim)).permute(2, 0, 3, 1, 4)
            k, v = torch.cat([kv[i, 0], k], 2), torch.cat([kv[i, 1], v], 2); outs.append(torch.stack([k, v]))
            h = h + a.out_proj((torch.softmax(q @ k.transpose(-1, -2) * a.head_dim ** -0.5 + mask, -1) @ v).transpose(1, 2).flatten(2))
            h = h + l.linear2(l.activation(l.linear1(l.norm2(h))))
        return m.out(m.norm(h[:, -1])), torch.stack(outs)
NAMES = list(bars.BARS_IN) + ["kv"]
def example(B, mm, n, rng):
    V = m.prev.num_embeddings - 1; F_ = m.feat.in_features
    x = dict(feat=rng.normal(size=(B, mm, F_)).astype(np.float32), prev=rng.integers(0, V, (B, mm)), ref=rng.integers(0, V, (B, mm)), refsim=rng.random((B, mm, 2)).astype(np.float32),
             pos=np.tile(np.arange(n, n + mm), (B, 1)), phase=np.tile(np.arange(n, n + mm) % 8, (B, 1)), slot=rng.integers(0, 5, B), meter=rng.integers(1, 20, B), pack=rng.integers(0, 5, B), fam=rng.integers(0, 4, B), code=rng.integers(0, 4, B))
    x = {k: (v if v.dtype == np.float32 else v.astype(np.int64)) for k, v in x.items()}; x["kv"] = np.zeros((NL, 2, B, H, n, dh), np.float32)
    return x
if __name__ == "__main__":
    out = sys.argv[1]; rng = np.random.default_rng(0); ex = example(4, 3, 5, rng); ex["kv"] = rng.normal(size=ex["kv"].shape).astype(np.float32)
    dyn = {k: ({0: "b", 1: "m"} if k in bars.BARS_IN[:6] else {0: "b"}) for k in bars.BARS_IN}; dyn["kv"] = {2: "b", 4: "n"}; dyn["scores"] = {0: "b"}; dyn["kv_out"] = {2: "b", 4: "nm"}
    torch.onnx.export(Step(m).eval(), tuple(torch.from_numpy(ex[k]) for k in NAMES), out, input_names=NAMES, output_names=["scores", "kv_out"], dynamic_axes=dyn, opset_version=17, dynamo=False)
    import onnxruntime as ort, os
    print("exported", out, f"{os.path.getsize(out) / 1e6:.1f} MB; layers {NL}, heads {H}, head width {dh}; kept work per call: {NL * 2 * H * dh * 4} bytes per row per half bar")
    # equality with the whole-window model: a window of 40 half bars, fed 1 at a time (and in one go), against m(...)[:, -1]
    B, Lw = 6, 40; full = example(B, Lw, 0, rng)
    with torch.no_grad(): want = m(*(torch.from_numpy(full[k]) for k in bars.BARS_IN)).numpy()
    for threads in (1, 8):
        so = ort.SessionOptions(); so.intra_op_num_threads = threads; s = ort.InferenceSession(out, so, providers=["CPUExecutionProvider"])
        kv = np.zeros((NL, 2, B, H, 0, dh), np.float32); worst = 0.0
        for i in range(Lw):
            sc, kv = s.run(None, {**{k: (full[k][:, i:i + 1] if k in bars.BARS_IN[:6] else full[k]) for k in bars.BARS_IN}, "kv": kv}); worst = max(worst, float(np.abs(sc - want[:, i]).max()))
        sc2, _ = s.run(None, {**{k: full[k] for k in bars.BARS_IN}, "kv": np.zeros((NL, 2, B, H, 0, dh), np.float32)})
        print(f"  {threads} thread(s): one half bar at a time against the whole-window model, largest difference {worst:.2e}; all 40 in one call, last scores {np.abs(sc2 - want[:, -1]).max():.2e}")
        for B in (16, 8):
            x = example(B, 1, 0, rng); kv = x["kv"]; t = []
            for i in range(160):
                n = kv.shape[4]
                if n >= 128: kv = kv[:, :, :, :, 64:]                       # as bars.cached: when the window is full, go on from its newer half
                t0 = time.perf_counter(); sc, kv = s.run(None, {**{k: x[k] for k in bars.BARS_IN}, "kv": kv}); t.append(time.perf_counter() - t0)
            t = np.array(t) * 1000; print(f"    {B:2d} rows: {np.median(t[:20]):.2f} ms a call with few kept, {np.median(t[100:]):.2f} ms with 64-128 kept (typical {np.median(t):.2f})")
    # the whole-window network as exported today, for comparison (64 and 128 half bars in view)
    import glob
    cur = sorted(glob.glob("/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad/site/models/bars.*.onnx"))
    if cur:
        so = ort.SessionOptions(); so.intra_op_num_threads = 8; s = ort.InferenceSession(cur[0], so, providers=["CPUExecutionProvider"]); names = [i.name for i in s.get_inputs()]
        for Lw in (64, 128):
            x = example(16, Lw, 0, rng); t0 = time.perf_counter()
            for _ in range(10): s.run(None, {k: x[k] for k in names})
            print(f"  whole-window network as exported today, 16 rows, {Lw} half bars in view, 8 threads: {(time.perf_counter() - t0) * 100:.1f} ms a call")
