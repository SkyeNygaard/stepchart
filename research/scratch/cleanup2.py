"""One-time edit (11-17, cleanup branch): one switch did two jobs. "honest" turned on the sound-start filter AND the
relabelling of charts by the level they reach; the whole-pipeline test turned both off, so it never measured the filter
the site runs with. Now: honest = the filter; relabel = the relabelling (unset: as honest, so the site and the app are
unchanged). src/endtoend.py runs the filter as the site does and leaves the levels as asked; honest=false gives the old
test path, relabel=true the labels the site would show."""
import pathlib
def edit(path, pairs):
    p = pathlib.Path(path); s = p.read_text()
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:70], s.count(a)); s = s.replace(a, b)
    p.write_text(s)
edit("src/generate.py", [
    ("""def chart_steps(mel, wav22, title, artist, music, meta, style="ddr_ac", seed=0, density=1.0, levels=None, honest=True, lead=None, inst=None):""",
     """def chart_steps(mel, wav22, title, artist, music, meta, style="ddr_ac", seed=0, density=1.0, levels=None, honest=True, lead=None, inst=None, relabel=None):"""),
    ("""    song = yield from timing_steps(mel, wav22, title, artist, music, meta, style, seed, density, levels, honest, lead, inst)""",
     """    song = yield from timing_steps(mel, wav22, title, artist, music, meta, style, seed, density, levels, honest, lead, inst, relabel)"""),
    ("""def timing_steps(mel, wav22, title, artist, music, meta, style="ddr_ac", seed=0, density=1.0, levels=None, honest=True, lead=None, inst=None):
    \"\"\"Generator (nets.drive): everything before the arrows - beats, tempo grid, the steps of every level asked for, and
    which levels the song really carries (honest). Returns""",
     """def timing_steps(mel, wav22, title, artist, music, meta, style="ddr_ac", seed=0, density=1.0, levels=None, honest=True, lead=None, inst=None, relabel=None):
    \"\"\"Generator (nets.drive): everything before the arrows - beats, tempo grid, the steps of every level asked for, and
    which levels the song really carries (relabel; unset: as honest). Returns"""),
    ("""        picked = [x for x in picked if len(x[2]) >= 8]
    if honest:
""", """        picked = [x for x in picked if len(x[2]) >= 8]
    if honest if relabel is None else relabel:
"""),
    ("""         honest=True, follow=None, crop=0.0, style_code=None, rhythm=None, stems=None):""", """         honest=True, follow=None, crop=0.0, style_code=None, rhythm=None, stems=None, relabel=None):"""),
    ("""    honest: a step the chooser is not confident about is only added where something audibly starts, and each chart is
            labelled with the level its density actually reaches (a sparse song tops out lower; duplicates are dropped).
            Turn off to get exactly the levels asked for (used by the whole-pipeline test).""",
     """    honest: a step is only written where something audibly starts or the timing model is itself confident.
    relabel (unset: as honest): each chart is labelled with the level its density actually reaches (a sparse song tops
            out lower; duplicates are dropped). Off gives exactly the levels asked for (the whole-pipeline test)."""),
    ("""levels, honest, lead,
                                   stems if need else None),""", """levels, honest, lead,
                                   stems if need else None, relabel),"""),
])
edit("src/endtoend.py", [("""levels=want, honest=bool(meta.get("honest", False)), crop=0,""", """levels=want, honest=bool(meta.get("honest", True)), relabel=bool(meta.get("relabel", False)), crop=0,""")])
print("edited")
