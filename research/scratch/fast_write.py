"""The left-to-right writer (fill2.decode, way "write") without its repeated work (NOTEBOOK 11-17, "Plan: where a song's
time goes with f6"). fill2 writes one half bar per pass and runs the whole network over the whole 256-half-bar window
on every pass. Here the two layers that hear the song both ways run once per window (nothing they read changes while
writing), and each writing layer keeps what it made of the half bars already written (keys and values), so a half bar
costs one position. Each half bar's inputs come from fill.pack_rows exactly as before; the draw is the same
(log-chances, the "other" rhythm and positions the chart may not use ruled out, Gumbel noise, the most likely).
  decode(m, row, seed, exact=False) -> the chart's half bars (fill.vp values), as fill2.decode(m, [row], "write", seed)[0]
  exact=True draws the random numbers as fill2 does (a fresh block for every half bar still to write, of which one row
  is used), for the identity check; False draws only the row it uses: the same procedure, other charts (like a new seed).
Only GUIDE=1 (the style counted once), which is what the generator runs."""
import numpy as np, torch, torch.nn.functional as F
import fill, bars
from fill import pack_rows, MASK, V, CTX

OTHER = torch.tensor([bars.OTHER])


def _step(L, h, K, Vc, k):
    """One writing layer (norm first, as nn.TransformerEncoderLayer in eval) for the half bar at k, given what it made of 0..k-1."""
    q, kk, v = F.linear(L.norm1(h), L.self_attn.in_proj_weight, L.self_attn.in_proj_bias).chunk(3, -1)
    K[:, k], Vc[:, k] = kk[:, 0], v[:, 0]
    H = L.self_attn.num_heads; sp = lambda z: z.reshape(z.shape[0], -1, H, z.shape[-1] // H).transpose(1, 2)
    att = F.scaled_dot_product_attention(sp(q), sp(K[:, :k + 1]), sp(Vc[:, :k + 1]))
    h = h + L.self_attn.out_proj(att.transpose(1, 2).reshape(h.shape))
    return h + L.linear2(L.activation(L.linear1(L.norm2(h))))


@torch.no_grad()
def scores_at(m, r, toks, a):
    """Generator: for k = 0, 1, ... of the window starting at a, yields (k, log-chances [V] of the half bar at a + k); the
    caller sets toks[a + k] before asking for the next."""
    x = pack_rows([r], [toks], [a]); m.feat.meter = x[7]
    meta = (m.slot(x[6]) + m.meter(x[7]) + m.pack(x[8]) + m.fam(x[9]) + m.code(x[10])).unsqueeze(1)
    E = m.enc(m.feat(x[0]) + m.pos(x[4]) + m.phase(x[5]) + meta, src_key_padding_mask=x[11])      # heard once for the whole window
    layers = list(m.tf.layers); d = E.shape[-1]; K = [E.new_zeros(1, CTX, d) for _ in layers]; Vs = [E.new_zeros(1, CTX, d) for _ in layers]
    ok = r.get("allowed")
    for k in range(min(len(r["tok"]) - a, CTX)):
        x = pack_rows([r], [toks], [a]); s = slice(k, k + 1)           # this half bar's inputs, from the half bars written so far
        h = E[:, s] + m.prev(x[1][:, s]) + m.ref(x[2][:, s]) + m.refsim(x[3][:, s]) + fill.like_in(m, x[3][:, s])
        if fill.POINT: h = h + m.more[0](x[12][:, s])
        for L, Kc, Vc in zip(layers, K, Vs): h = _step(L, h, Kc, Vc, k)
        lp = torch.log_softmax(m.out(m.norm(h))[0, 0].cpu().double().index_fill(0, OTHER, -1e9), -1).numpy()
        if ok is not None: lp[(fill.vp & ~ok[a + k]) != 0] = -np.inf
        yield k, lp


def decode(m, r, seed, exact=False):
    assert fill.LTR, "a left-to-right network only"
    g = np.random.default_rng(seed); n = len(r["tok"]); toks = np.full(n, MASK, np.int64)
    for a in range(0, n, CTX):
        w = min(n - a, CTX)
        for k, lp in scores_at(m, r, toks, a):
            toks[a + k] = int((lp + (g.gumbel(size=(w - k, V))[0] if exact else g.gumbel(size=V))).argmax())
    return fill.vp[toks]
