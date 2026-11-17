"""Patch src/generate.py: every freeze ends at least one beat before the song's audio does (Skye, 11-16: "make sure all holds end
by the time the song ends, end a beat before if they don't ... okay to be a hard coded rule"). In the test runs 7-10 of
~3,800 freezes ended after the audio (up to 4 s past), 10-18 within its last beat. Applied to the arrows as written
(arrow_charts), after every random draw, so nothing else in a chart changes; a freeze that starts less than a quarter beat
before the limit becomes a plain step.
  python research/scratch/patch_holds.py      (apply once; refuses if the anchor is not found exactly once)"""
import pathlib
p = pathlib.Path("src/generate.py"); s = p.read_text()
a = """        for k, st in zip(redo, again):
            out[k] = st
    return dict(zip(idx, out))
"""
b = """        for k, st in zip(redo, again):
            out[k] = st
    last = float(np.floor(song["grid"].beat_at(len(song["mel"]) / FPS))) - 1.0      # a whole beat before the music's last beat
    return {i: end_holds(st, last) for i, st in zip(idx, out)}


def end_holds(steps, last):
    \"\"\"Every freeze ends by beat `last` (one beat before the song's audio ends); one that would be under a quarter beat
    long becomes a plain step. steps: [(beat, panels 0 none / 1 step / 2 freeze, freeze lengths in beats)].\"\"\"
    out = []
    for b, st, hl in steps:
        st, hl = list(st), list(hl)
        for p in range(len(st)):
            if st[p] == 2 and b + hl[p] > last:
                st[p], hl[p] = (2, last - b) if last - b >= 0.25 else (1, 0.0)
        out.append((b, st, hl))
    return out
"""
assert s.count(a) == 1, s.count(a)
s = s.replace(a, b)
c = """    if len(sys.argv) == 1:                                        # no arguments: self-check of the selection helper"""
assert s.count(c) == 1
s = s.replace(c, """    if len(sys.argv) == 1:                                        # end_holds: a freeze past the limit is cut back to it, one too short
        assert end_holds([(10.0, [2, 0, 1, 2], [4.0, 0, 0, 1.0]), (13.9, [0, 2, 0, 0], [0, 2.0])], 13.0) == [(10.0, [2, 0, 1, 2], [3.0, 0, 0, 1.0]), (13.9, [0, 1, 0, 0], [0, 0.0])]
""" + c)
p.write_text(s); print("patched src/generate.py")
