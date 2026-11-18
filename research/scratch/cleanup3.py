"""One-time edit (11-17, cleanup branch): the arrow network is told how dense the chart is. In training that is steps per
second between the chart's first and last step (src/index.py); at generation it was steps per second of "music with
confident moments" - a larger number on any song with long stretches the chart leaves empty. Now computed as in training.
(The per-second figure used to LABEL a chart by the level it reaches is unchanged.) This changes arrows; ident_cpu.py is
used to see how much, and a run on the test cuts decides whether it stays."""
import pathlib
p = pathlib.Path("src/generate.py"); s = p.read_text()
a = """todo.append(dict(t=t, beat=b, slot=slot, style=STYLES[style], nps=per_second(t), level=level,"""
b = """todo.append(dict(t=t, beat=b, slot=slot, style=STYLES[style], nps=len(t) / max(float(t[-1] - t[0]), 1.0), level=level,     # (steps a second, first step to last: as the arrow network was trained, index.py)"""
assert s.count(a) == 1; p.write_text(s.replace(a, b)); print("edited")
