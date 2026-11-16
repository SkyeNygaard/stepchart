"""generate.py: with the bar model and no separated instruments, each level's timing is asked for just before that
level's rhythm instead of all 19 before any rhythm (the hardest level's first: it says where the chart starts and ends).
Same requests, same answers, another order - so a browser can run the timing network beside the bar network
(web/worker.js, web/placer.js). The charts must come out identical (identity run after this)."""
import pathlib, sys
p = pathlib.Path("src/generate.py"); s = p.read_text()
def sub(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:70]); s = s.replace(old, new)
sub('''    probs = {}
    for slot, level in wanted:
        probs[level] = yield from predict_steps(mel, bf, slot, STYLES[style], pack=pack, meter=level)
''', '''    probs, top = {}, max(wanted, key=lambda x: x[1])
    # With the bar model and no separated instruments, only the hardest level's timing is needed before the rhythm starts
    # (it says where the chart begins and ends); every other level's is asked for just before that level's rhythm
    # (bar_rhythms, "late"). Same requests and answers in another order: a browser runs the two networks side by side.
    late = bool(meta.get("bars")) and inst is None
    for slot, level in ([top] if late else wanted):
        probs[level] = yield from predict_steps(mel, bf, slot, STYLES[style], pack=pack, meter=level)
''')
sub('''        moved = probs if arc is None else {lv: (lambda q: 1 / (1 + np.exp(-(np.log(q / (1 - q)) + arc))))(np.clip(p.astype(np.float64), 1e-6, 1 - 1e-6)).astype(np.float32)
                                           for lv, p in probs.items()}        # denser where the song is intense, sparser where it is mellow
        picked, info["style_code"] = yield from bar_rhythms(meta, wanted, moved, grid, mel, events, style, honest, seed, title, pack, density, lead, alive, None if led is None else led["lift"], sure)''',
    '''        push = (lambda p: p) if arc is None else (lambda p: (lambda q: 1 / (1 + np.exp(-(np.log(q / (1 - q)) + arc))))(np.clip(p.astype(np.float64), 1e-6, 1 - 1e-6)).astype(np.float32))
        moved = {lv: push(p) for lv, p in probs.items()}          # denser where the song is intense, sparser where it is mellow

        def later(slot, level):                                   # (generator) a level's timing, asked for when its rhythm is about to be written
            probs[level] = yield from predict_steps(mel, bf, slot, STYLES[style], pack=pack, meter=level)
            return push(probs[level])
        picked, info["style_code"] = yield from bar_rhythms(meta, wanted, moved, grid, mel, events, style, honest, seed, title, pack, density, lead, alive, None if led is None else led["lift"], sure,
                                                             later if late else None)''')
sub('''def bar_rhythms(meta, wanted, probs, grid, mel, events, style, honest, seed, title, pack, density=1.0, lead=None, alive=None, lift=None, sure=None):''',
    '''def bar_rhythms(meta, wanted, probs, grid, mel, events, style, honest, seed, title, pack, density=1.0, lead=None, alive=None, lift=None, sure=None, later=None):''')
sub('''    for slot, level in sorted(wanted, key=lambda x: x[1]):
        ok = (fr >= first)''', '''    for slot, level in sorted(wanted, key=lambda x: x[1]):
        if level not in probs:                                  # its timing was left for now (timing_steps, "late")
            probs[level] = yield from later(slot, level)
        ok = (fr >= first)''')
compile(s, "src/generate.py", "exec")
if "--dry" in sys.argv: print("dry run fine")
else: p.write_text(s); print("generate.py patched")
