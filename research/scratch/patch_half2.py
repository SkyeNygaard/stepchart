import pathlib
p = pathlib.Path("src/export_onnx.py"); s = p.read_text()
def sub(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:70]); s = s.replace(a, b)
sub('''        song = drive(generate.timing_steps(mel, wav22, "T", "A", "t.ogg", meta), ort)
        a, b = ({c["level"]: len(c["t"]) for c in x["todo"]} for x in (song, ref_song)); both = sorted(set(a) & set(b))
        near = len(both) >= 0.75 * max(len(a), len(b)) and all(abs(a[l] / b[l] - 1) <= 0.1 for l in both)
        rows.append(("whole analysis with every network from ONNX Runtime: three quarters of the levels shared, their step counts within 10%",
                     f"levels {sorted(a)} against {sorted(b)}; shared levels' steps {[a[l] for l in both]} against {[b[l] for l in both]}", near))
''', '''        def alike(song):
            x, y = ({c["level"]: len(c["t"]) for c in s["todo"]} for s in (song, ref_song)); both = sorted(set(x) & set(y))
            return (f"levels {sorted(x)} against {sorted(y)}; shared levels' steps {[x[l] for l in both]} against {[y[l] for l in both]}",
                    len(both) >= 0.75 * max(len(x), len(y)) and all(abs(x[l] / y[l] - 1) <= 0.1 for l in both))
        rows.append(("whole analysis with every network from ONNX Runtime: three quarters of the levels shared, their step counts within 10%",
                     *alike(drive(generate.timing_steps(mel, wav22, "T", "A", "t.ogg", meta), ort))))
''')
sub('''            song = drive(generate.timing_steps(mel, wav22, "T", "A", "t.ogg", meta), ort)
            a_, b_ = ({c["level"]: len(c["t"]) for c in x["todo"]} for x in (song, ref_song)); both = sorted(set(a_) & set(b_))
            rows.append(("16-bit weights, whole analysis: three quarters of the levels shared, their step counts within 10%", f"levels {sorted(a_)} against {sorted(b_)}; "
                         f"shared levels' steps {[a_[l] for l in both]} against {[b_[l] for l in both]}", len(both) >= 0.75 * max(len(a_), len(b_)) and all(abs(a_[l] / b_[l] - 1) <= 0.1 for l in both)))
''', '''            rows.append(("16-bit weights, whole analysis: three quarters of the levels shared, their step counts within 10%",
                         *alike(drive(generate.timing_steps(mel, wav22, "T", "A", "t.ogg", meta), ort))))
''')
p.write_text(s)
