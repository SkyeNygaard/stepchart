"""Scratch: the bar-rhythm model without re-reading the earlier bars on every call (to become bars.cached).
  python fastbars.py [model=b5] [rows=16]    same scores as the full pass? and milliseconds per call, on the CPU"""
import sys, time, numpy as np, torch
sys.path.insert(0, "src")
import bars
from bars import BARS_IN


def cached(model):
    """run(x) -> the scores for the newest bar [rows, V], as model(...)[:, -1] gives them - but only the newest bar goes
    through the network. The model looks backwards only, so what each layer made of the earlier bars does not change
    from one call to the next; it is kept (per layer, the "keys" and "values" the newest bar looks back at).
    rhythm_steps sends the whole window every time, so nothing has to be told: if the rows are the ones of the call
    before with one bar added, the kept work is used; if not (new charts, drafts swapped), it is made again.
    One difference from the full pass: when the window is full and slides, the full pass re-reads all of it; this
    starts again from its newer half, so a bar looks back between half a window and a whole one."""
    import torch.nn.functional as F
    H, st = model.tf.layers[0].self_attn.num_heads, {}

    def run(x):
        B, L = x["prev"].shape; n = st.get("n", -1); who = np.stack([x[k] for k in BARS_IN[6:]])
        same = st.get("B") == B and np.array_equal(who, st["who"])
        if not (same and n < L and np.array_equal(x["prev"][:, L - 1 - n:L - 1], st["prev"])):
            st.update(kv=[None] * len(model.tf.layers), prev=x["prev"][:, :0]); n = st["n"] = 0
            lo = L - max(L // 2, 1) if same and L > 1 else 0          # the window slid: its newer half; anything else: all of it
        else:
            lo = L - 1
        t = {k: torch.from_numpy(np.ascontiguousarray(x[k] if k in BARS_IN[6:] else x[k][:, lo:])) for k in BARS_IN}
        with torch.no_grad():
            h = model.feat(t["feat"]) + model.prev(t["prev"]) + model.ref(t["ref"]) + model.refsim(t["refsim"]) + model.pos(t["pos"]) + model.phase(t["phase"])
            h = h + (model.slot(t["slot"]) + model.meter(t["meter"]) + model.pack(t["pack"]) + model.fam(t["fam"]) + model.code(t["code"])).unsqueeze(1)
            m = h.shape[1]; see = torch.ones(m, n + m, dtype=torch.bool).tril(n)       # a new bar sees every kept bar and the new ones up to itself
            for i, layer in enumerate(model.tf.layers):
                a = layer.self_attn; q, k, v = (z.reshape(B, m, H, -1).transpose(1, 2) for z in F.linear(layer.norm1(h), a.in_proj_weight, a.in_proj_bias).chunk(3, -1))
                if st["kv"][i] is not None:
                    k, v = torch.cat([st["kv"][i][0], k], 2), torch.cat([st["kv"][i][1], v], 2)
                st["kv"][i] = (k, v)
                h = h + a.out_proj(F.scaled_dot_product_attention(q, k, v, attn_mask=see).transpose(1, 2).reshape(B, m, -1))
                h = h + layer.linear2(F.gelu(layer.linear1(layer.norm2(h))))
            out = model.out(model.norm(h[:, -1]))
        st.update(B=B, who=who, n=n + m, prev=x["prev"][:, L - (n + m):])
        return [out.float().numpy()]
    return run


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "b5"; B = int(sys.argv[2]) if len(sys.argv) > 2 else 16
    model, ck = bars.load_model(name, torch.device("cpu")); V = len(ck["vocab"]); F_ = model.feat.in_features; rng = np.random.default_rng(0); N, W = 300, 128
    full = {"feat": rng.normal(size=(B, N, F_)).astype(np.float32), "prev": rng.integers(0, V, (B, N)), "ref": rng.integers(0, V + 2, (B, N)), "refsim": rng.random((B, N, 2)).astype(np.float32),
            "pos": np.tile(np.minimum(np.arange(N), 255), (B, 1)), "phase": np.tile(np.arange(N) % 8, (B, 1)),
            "slot": rng.integers(0, 5, B), "meter": rng.integers(1, 20, B), "pack": rng.integers(0, ck["n_packs"], B), "fam": rng.integers(0, 4, B), "code": rng.integers(0, 9, B)}
    win = lambda i: {k: (v if v.ndim == 1 and k in BARS_IN[6:] else v[:, max(0, i + 1 - W):i + 1]) for k, v in full.items()}
    whole = lambda x: model(*(torch.from_numpy(np.ascontiguousarray(x[k])) for k in BARS_IN))[:, -1].detach().numpy()
    fast = cached(model); worst = 0.0; drift = []; t_fast = t_full = 0.0
    with torch.no_grad():
        for i in range(N):
            x = win(i); t = time.time(); a = fast(x)[0]; t_fast += time.time() - t
            if i < W or i % 16 == 0:
                t = time.time(); b = whole(x); dt = time.time() - t
                if i < W:
                    worst = max(worst, float(np.abs(a - b).max()))
                else:                                               # past the first window the two differ on purpose: how far apart are the choices?
                    pa, pb = (np.exp(z - z.max(1, keepdims=True)) for z in (a, b)); pa /= pa.sum(1, keepdims=True); pb /= pb.sum(1, keepdims=True)
                    drift.append(float(0.5 * np.abs(pa - pb).sum(1).mean())); t_full += dt
    assert worst < 2e-3, worst
    print(f"{name}, {B} rows: first {W} bars, largest difference in any score {worst:.1e} (scores span about +-10)")
    print(f"after the window slides: the two sets of chances differ by {np.mean(drift):.3f} on average (0 = identical, 1 = nothing in common), worst {np.max(drift):.3f}")
    print(f"CPU, per call: kept {1000 * t_fast / N:.2f} ms | full pass at a full window {1000 * t_full / max(len(drift), 1):.1f} ms")
