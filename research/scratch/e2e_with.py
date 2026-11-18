"""Run a script (src/endtoend.py, research/scratch/drumless.py, ...) with the networks changed after loading, src/ untouched:
  python research/scratch/e2e_with.py [half] [v4] [filter] <script> [its arguments]
filter: the "only where a sound starts" filter of generate.bar_rhythms ON while the charts keep exactly the levels asked for.
      (The site runs with it on; endtoend.py's honest=false turns it off TOGETHER with the relabelling of charts by the
      level they reach, and honest=true turns both on, so neither measures the filter alone.)
half: the timing, rhythm, writer and arrow networks' weights (every float tensor of 1024+ numbers, as src/export_onnx.py half()
      picks them) rounded to 16-bit numbers and back - what the site's half-size files hold. The beat tracker is untouched.
v4:   timing networks loaded by v4.load, which reads both v3e-style and v4 checkpoints (runs/v4 is a Placer4).
No flags: the script exactly as it is (the identity check of this wrapper)."""
import sys, runpy, torch
sys.path[:0] = ["src", "research/scratch"]
import generate, arrows, bars, place3

flags = []
while sys.argv[1] in ("half", "v4", "filter"): flags.append(sys.argv.pop(1))

def r16(m, what):
    n = 0
    with torch.no_grad():
        for t in [*m.parameters(), *m.buffers()]:
            if t.is_floating_point() and t.numel() >= 1024: t.copy_(t.half().float()); n += 1
    print(f"e2e_with: {what} weights rounded to 16 bits ({n} tensors)", file=sys.stderr)
    return m

lp, la, lb = place3.load_model, arrows.load_model, bars.load_model
if "v4" in flags:
    import v4; lp = lambda name, dev, *a: v4.load(name, dev)
if "half" in flags:
    place3.load_model = lambda *a: (lambda m, ck: (r16(m, "timing"), ck))(*lp(*a))
    arrows.load_model = lambda *a: r16(la(*a), "arrow")
    bars.load_model = lambda *a: (lambda m, ck: (r16(m, "rhythm"), ck))(*lb(*a))
    import writer; lw = writer.load                                 # 11-18: the rhythm writer f6 too (kept per name: rounding twice is rounding once)
    writer.load = lambda name: r16(lw(name), "writer")
else:
    place3.load_model = lp
generate.load_placer, generate.load_arrows = place3.load_model, arrows.load_model   # bound by name at import
if "filter" in flags:
    _br = generate.bar_rhythms
    def _filtered(meta_, wanted, probs, grid, *x, **kw): return (yield from _br(meta_, wanted, probs, grid, *x[:3], True, *x[4:], **kw))   # x[3] = honest
    generate.bar_rhythms = _filtered
print("e2e_with:", flags or "no changes", file=sys.stderr)
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
