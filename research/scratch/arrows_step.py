"""Micro-benchmark: the arrow network as "one new step" with kept work (as bars_step.py for the bar network). Exports
it, checks it against the whole-window model on a growing window, and times one call here.  python arrows_step.py <out.onnx>"""
import sys, time, json, os, numpy as np, torch, torch.nn.functional as F
sys.path.insert(0, "src")
import arrows
from nets import ARROWS_IN
meta = json.load(open("runs/meta.json")); m = arrows.load_model(meta["arrows"], torch.device("cpu")).eval(); L0 = m.tf.layers[0].self_attn; H, dh, NL = L0.num_heads, L0.head_dim, len(m.tf.layers)
class Step(torch.nn.Module):
    def __init__(self, m): super().__init__(); self.m = m
    def forward(self, f, sub, bar, prev, slot, style, lognps, aud, pack, meter, sty, ref, refsim, kv):
        m = self.m; new, n = f.shape[1], kv.shape[4]
        x = m.feat(f) + m.sub(sub) + m.bar(bar) + m.prev(prev) + m.posn(torch.arange(new) + n) + m.ref(ref) + m.refsim(refsim) + m.aud(aud)
        x = x + (m.slot(slot) + m.style(style) + m.nps(lognps.unsqueeze(-1))).unsqueeze(1) + (m.pack(pack) + m.meter(meter) + m.sty(sty)).unsqueeze(1)
        see = torch.arange(n + new).unsqueeze(0) <= torch.arange(new).unsqueeze(1) + n
        mask = torch.zeros(new, n + new).masked_fill(~see, float("-inf")); grown = []
        for i, l in enumerate(m.tf.layers):
            a = l.self_attn
            q, k, v = F.linear(l.norm1(x), a.in_proj_weight, a.in_proj_bias).unflatten(-1, (3, a.num_heads, a.head_dim)).permute(2, 0, 3, 1, 4)
            k, v = torch.cat([kv[i, 0], k], 2), torch.cat([kv[i, 1], v], 2); grown.append(torch.stack([k, v]))
            x = x + a.out_proj((torch.softmax(q @ k.transpose(-1, -2) * a.head_dim ** -0.5 + mask, -1) @ v).transpose(1, 2).flatten(2))
            x = x + l.linear2(l.activation(l.linear1(l.norm2(x))))
        h = m.norm(x[:, -1])
        return m.tok(h), h, torch.stack(grown)
NAMES = list(ARROWS_IN) + ["kv"]
def example(B, L, rng):
    x = dict(f=rng.normal(size=(B, L, arrows.NF)).astype(np.float32), sub=rng.integers(0, 48, (B, L)), bar=rng.integers(0, 4, (B, L)), prev=rng.integers(0, arrows.NTOK, (B, L)), slot=rng.integers(0, 5, B), style=rng.integers(0, 4, B),
             lognps=rng.normal(size=B).astype(np.float32), aud=rng.normal(size=(B, L, arrows.NAUD)).astype(np.float32), pack=rng.integers(0, 5, B), meter=rng.integers(1, 20, B), sty=rng.random((B, 3)).astype(np.float32),
             ref=rng.integers(0, arrows.NTOK, (B, L)), refsim=rng.random((B, L, 2)).astype(np.float32))
    return {k: (v if v.dtype == np.float32 else v.astype(np.int64)) for k, v in x.items()}
if __name__ == "__main__":
    out = sys.argv[1]; rng = np.random.default_rng(0); ex = example(3, 4, rng); ex["kv"] = rng.normal(size=(NL, 2, 3, H, 5, dh)).astype(np.float32)
    seq = ("f", "sub", "bar", "prev", "aud", "ref", "refsim"); dyn = {k: ({0: "b", 1: "m"} if k in seq else {0: "b"}) for k in ARROWS_IN}; dyn.update(kv={2: "b", 4: "n"}, tok={0: "b"}, h={0: "b"}, kv_out={2: "b", 4: "nm"})
    torch.onnx.export(Step(m).eval(), tuple(torch.from_numpy(ex[k]) for k in NAMES), out, input_names=NAMES, output_names=["tok", "h", "kv_out"], dynamic_axes=dyn, opset_version=17, dynamo=False)
    import onnxruntime as ort
    print("exported", out, f"{os.path.getsize(out) / 1e6:.1f} MB; layers {NL}, heads {H}, head width {dh}; inputs per step: {arrows.NF} + {arrows.NAUD} numbers")
    B, Lw = 4, 60; full = example(B, Lw, rng)
    with torch.no_grad(): hid = m(*(torch.from_numpy(full[k]) for k in ARROWS_IN)); want_tok, want_h = m.tok(hid).numpy(), hid.numpy()
    for threads in (1, 8):
        so = ort.SessionOptions(); so.intra_op_num_threads = threads; s = ort.InferenceSession(out, so, providers=["CPUExecutionProvider"])
        kv = np.zeros((NL, 2, B, H, 0, dh), np.float32); worst = 0.0
        for i in range(Lw):
            tok, h, kv = s.run(None, {**{k: (full[k][:, i:i + 1] if k in seq else full[k]) for k in ARROWS_IN}, "kv": kv}); worst = max(worst, float(np.abs(tok - want_tok[:, i]).max()), float(np.abs(h - want_h[:, i]).max()))
        print(f"  {threads} thread(s): one step at a time against the whole-window model over {Lw} steps, largest difference {worst:.2e}")
        for B in (1, 10):
            x = example(B, 1, rng); kv = np.zeros((NL, 2, B, H, 0, dh), np.float32); t = []
            for i in range(300):
                if kv.shape[4] >= 192: kv = np.ascontiguousarray(kv[:, :, :, :, 96:])       # (timing only: the real restart reads the newer half afresh)
                t0 = time.perf_counter(); tok, h, kv = s.run(None, {**x, "kv": kv}); t.append(time.perf_counter() - t0)
            t = np.array(t) * 1000; print(f"    {B:2d} chart(s): {np.median(t[:30]):.2f} ms a step with few kept, {np.median(t[150:]):.2f} ms with 96-192 kept")
