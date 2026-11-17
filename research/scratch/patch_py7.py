"""bars.rhythm_steps: the requests as views into arrays made once per call (when the charts are equally long and no drafts
get swapped), instead of building every chart's window again - and doubling it for the style code - on every bar.
Same numbers in every request, so the same rhythms (self-check in bars.py; identity run).  python patch_py7.py [--dry]"""
import pathlib, sys
p = pathlib.Path("src/bars.py"); s = p.read_text()
def sub(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:80]); s = s.replace(old, new)
sub('''    for i in range(max(n, default=0)):
        act = [j for j in range(len(charts)) if n[j] > i]; a = max(0, i + 1 - charts[0].get("ctx", CTX))     # (half-bar models look back twice as many choices)
        xs = [inputs(charts[j], toks[j], V, a, i + 1) for j in act]
        x = {k: np.stack([x_[q] for x_ in xs]) for q, k in enumerate(BARS_IN[:6])}
        x.update({k: np.array([charts[j][c] for j in act], np.int64) for k, c in zip(BARS_IN[6:], ("slot", "meter", "pack", "style", "code"))})
        g = np.array([charts[j].get("guide", 1.0) for j in act], np.float32)
        if (g != 1).any():      # the style code turned up (or down): go g times as far as the code moves the scores from "no style told"
            logit, plain = np.split((yield "bars", {k: np.concatenate([v, np.zeros_like(v) if k == "code" else v]) for k, v in x.items()})[0], 2)   # (both in one call)
            logit = plain + g[:, None] * (logit - plain)
        else:
            logit = (yield "bars", x)[0]
''', '''    # Equally long charts with no drafts swapped (every song made by generate.py): the inputs of ALL bars are laid out once,
    # the rows doubled if the style code is turned up, and each request is a view of the bars in sight; only "the choice
    # before" and "the choice of the bar it sounds like" are filled in as bars are written. (Before, every request built
    # each chart's window again and doubled it: half of this function's time, more in a browser.)
    whole = None
    if charts and len(set(n)) == 1 and resample is None:
        C = len(charts); one = [inputs(c, toks[j], V, 0, n[0]) for j, c in enumerate(charts)]
        whole = {k: np.stack([x_[q] for x_ in one]) for q, k in enumerate(BARS_IN[:6])}
        whole.update({k: np.array([c[key] for c in charts], np.int64) for k, key in zip(BARS_IN[6:], ("slot", "meter", "pack", "style", "code"))})
        if any(c.get("guide", 1.0) != 1 for c in charts):
            whole = {k: np.concatenate([v, np.zeros_like(v) if k == "code" else v]) for k, v in whole.items()}
        twin = np.stack([c["twin"] for c in charts]); rows = np.arange(C); T = np.stack(toks); toks = list(T)      # (toks[j] are rows of T from here on)
    for i in range(max(n, default=0)):
        act = [j for j in range(len(charts)) if n[j] > i]; a = max(0, i + 1 - charts[0].get("ctx", CTX))     # (half-bar models look back twice as many choices)
        g = np.array([charts[j].get("guide", 1.0) for j in act], np.float32)
        if whole is not None:
            for r0 in range(0, len(whole["prev"]), C):          # (once, or twice when the rows are doubled)
                whole["prev"][r0:r0 + C, i] = T[:, i - 1] if i else V
                whole["ref"][r0:r0 + C, i] = np.where(twin[:, i] >= 0, T[rows, np.maximum(twin[:, i], 0)], V + 1)
            out = (yield "bars", {k: v[:, a:i + 1] if k in BARS_IN[:6] else v for k, v in whole.items()})[0]
            logit = out if len(out) == C else (lambda lg, plain: plain + g[:, None] * (lg - plain))(*np.split(out, 2))
        else:
            xs = [inputs(charts[j], toks[j], V, a, i + 1) for j in act]
            x = {k: np.stack([x_[q] for x_ in xs]) for q, k in enumerate(BARS_IN[:6])}
            x.update({k: np.array([charts[j][c] for j in act], np.int64) for k, c in zip(BARS_IN[6:], ("slot", "meter", "pack", "style", "code"))})
            if (g != 1).any():      # the style code turned up (or down): go g times as far as the code moves the scores from "no style told"
                logit, plain = np.split((yield "bars", {k: np.concatenate([v, np.zeros_like(v) if k == "code" else v]) for k, v in x.items()})[0], 2)   # (both in one call)
                logit = plain + g[:, None] * (logit - plain)
            else:
                logit = (yield "bars", x)[0]
''')
sub('''    print("bars.py self-check passed")''', '''    # rhythm_steps: requests from arrays made once (the usual path) against windows built again at every bar (the path taken
    # when drafts may be swapped): the same numbers in every request, so the same rhythms
    def told(swap):
        seen = []; ch = [dict(feats=rng.normal(size=(40, 16, 3)).astype(np.float16), b0=1, slot=2, meter=8 + k, pack=0, style=0, code=2, seed=[5, k], guide=1.5, ctx=12) for k in range(3)]
        def answer(name, x):
            seen.append({k: np.array(v) for k, v in x.items()}); r = np.random.default_rng(len(seen)); return [r.normal(size=(len(x["slot"]), 5)).astype(np.float32)]
        from nets import drive
        return drive(rhythm_steps(ch, np.array([-1, 1, 3, 5, 15]), resample=(10 ** 9, None) if swap else None), answer), seen
    (pa, sa), (pb, sb) = told(False), told(True)
    assert len(sa) == len(sb) == 40 and all(np.array_equal(p, q) for p, q in zip(pa, pb)) and all(set(u) == set(v) and all(np.array_equal(u[k], v[k]) and u[k].dtype == v[k].dtype for k in u) for u, v in zip(sa, sb))
    print("bars.py self-check passed")''')
compile(s, "src/bars.py", "exec")
if "--dry" in sys.argv: print("dry run fine")
else: p.write_text(s); print("bars.py patched")
