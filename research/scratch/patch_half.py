import pathlib
p = pathlib.Path("src/export_onnx.py"); s = p.read_text()
def sub(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:70]); s = s.replace(a, b)

sub('''--half: store the beat tracker's weights (83 MB) as 16-bit numbers: half the download, arithmetic still 32-bit. Not exact:
        on 12 songs, 11 kept every beat and bar start, one (270 s) gained one beat and moved one bar start.
''', '''--half: after the checks below pass, store the weights of every network but the beat tracker as 16-bit numbers (HALVED):
        half the download, arithmetic still 32-bit. Not exact - the weights lose their last digits - so the halved files are
        compared with PyTorch again, loosely (step probability within 0.01, scores within 0.05). The beat tracker stays
        whole: it is 10 MB, everything stands on its beats, and halving the larger tracker moved a beat on 1 song of 12.
''')
sub('''SONG_SM = "songs/Dance Music/Dance Music.sm"      # charts the generator wrote for SONG: real step times to write arrows on
''', '''SONG_SM = "songs/Dance Music/Dance Music.sm"      # charts the generator wrote for SONG: real step times to write arrows on
HALVED = ("placer_front", "placer_back", "arrows", "dur", "bars")   # --half: these networks' weights go out as 16-bit numbers
''')
sub('''    if a.half:
        half(out / "beats.onnx")

''', '\n')
sub('''    json.dump(dict(meta, rhythm=f"models/{trees}", files=files, data=data, arrows_flags={"use_audio": arrow.use_audio, "n_packs": arrow.n_packs, "use_ref": arrow.use_ref},
                   sources={"beats": source(hub), "placer": source(f"runs/{meta['placer']}/best.pt"), "arrows": source(f"runs/{meta['arrows']}/best.pt"),
                            "rhythm": source(meta["rhythm"]), **({"bars": source(f"runs/{meta['bars']}/best.pt")} if bar_net is not None else {})},
                   beats_half=a.half, arrows_kv=arrows_kv, **({"bars_kv": kv_dims} if bar_net is not None else {})), open(out / "meta.json", "w"), indent=1)
''', '''    def settings(halved=()):
        json.dump(dict(meta, rhythm=f"models/{trees}", files=files, data=data, arrows_flags={"use_audio": arrow.use_audio, "n_packs": arrow.n_packs, "use_ref": arrow.use_ref},
                       sources={"beats": source(hub), "placer": source(f"runs/{meta['placer']}/best.pt"), "arrows": source(f"runs/{meta['arrows']}/best.pt"),
                                "rhythm": source(meta["rhythm"]), **({"bars": source(f"runs/{meta['bars']}/best.pt")} if bar_net is not None else {})},
                       halved=list(halved), arrows_kv=arrows_kv, **({"bars_kv": kv_dims} if bar_net is not None else {})), open(out / "meta.json", "w"), indent=1)
    settings()
''')
sub('''        tol = 0.05 if a.half and name == "beats" else 1e-5 if name == "placer" else 1e-3   # logits; with 16-bit weights only the beat times must agree
''', '''        tol = 1e-5 if name == "placer" else 1e-3
''')
sub('''                     diff < (1e-3 if a.half else 1e-4)))                 # it also reads the beat tracker's activations
''', '''                     diff < 1e-4))                                        # it also reads the beat tracker's activations
''')
sub('''    w = max(len(r[0]) for r in rows)
''', '''    if a.half and all(ok for *_, ok in rows):                    # 5. the same files with 16-bit weights, against PyTorch's answers again
        for n in [n for n in HALVED if n in files]:
            f = out / f"{n}.onnx"; f.write_bytes(b"".join((out / q).read_bytes() for q in files[n]["parts"]))
            for q in files[n]["parts"]:
                (out / q).unlink()
            half(f); files[n] = publish(out, f)
        settings(HALVED); ort = ort_runner(out)
        for name in ("placer", "arrows", "dur") + (("bars",) if bar_net is not None else ()):
            diff = max(float(np.abs(np.asarray(o) - r).max()) for n, x, got in log if n == name for o, r in zip(ort(name, x), got))
            rows.append((f"16-bit weights, {name}: largest output difference from PyTorch, the same requests", f"{diff:.2e}", diff < (0.01 if name == "placer" else 0.05)))
        if bar_net is not None:                                  # and running freely: the wiring check (b) above
            song = drive(generate.timing_steps(mel, wav22, "T", "A", "t.ogg", meta), ort)
            a_, b_ = ({c["level"]: len(c["t"]) for c in x["todo"]} for x in (song, ref_song)); both = sorted(set(a_) & set(b_))
            rows.append(("16-bit weights, whole analysis: three quarters of the levels shared, their step counts within 10%", f"levels {sorted(a_)} against {sorted(b_)}; "
                         f"shared levels' steps {[a_[l] for l in both]} against {[b_[l] for l in both]}", len(both) >= 0.75 * max(len(a_), len(b_)) and all(abs(a_[l] / b_[l] - 1) <= 0.1 for l in both)))
    w = max(len(r[0]) for r in rows)
''')
sub('''help="beat tracker weights in 16 bits: half the download, not exactly the same beats (see above)")''', '''help="weights of every network but the beat tracker in 16 bits: half the download, answers very slightly different (see above)")''')
p.write_text(s)
