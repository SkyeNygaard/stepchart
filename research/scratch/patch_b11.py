"""Patch src/bars.py and src/generate.py for rhythm networks that are (a) told what to aim for and (b) pointed at the half bar
that SOUNDS most alike (NOTEBOOK 11-16 evening). Both are read off the network's stock file, so every network trained before
behaves exactly as it did (identity check after applying):
  stock["aim"]      19 numbers: per level, the log of what the network was told during training (train_aim.py). The
                    generator appends it as one more per-half-bar input, and does NOT run the density dial (one draft).
  stock["pointer"]  present: "the earlier half bar most alike" comes from bars.sound_twins instead of bars.twin_bars.
  python research/scratch/patch_b11.py      (apply once; refuses if an anchor is not found exactly once)"""
import pathlib

def sub(path, pairs):
    p = pathlib.Path(path); s = p.read_text()
    for a, b in pairs:
        assert s.count(a) == 1, (path, s.count(a), a[:60])
        s = s.replace(a, b)
    p.write_text(s); print("patched", path)

sub("src/bars.py", [("""def inputs(r, tok, V, a, b):
""", '''def sound_twins(mel, edges, b0):
    """For every half bar: the same half of the earlier whole bar, two or more back, that SOUNDS most alike (80 bands x 8
    slices per half bar), and how alike (-1..1; no floor - the network is told the number). mel [frames of 10 ms, bands];
    edges: seconds of the half-bar lines (one more than there are half bars); b0: the first half bar's number (even = the
    first half of a bar). On human charts a half bar is exactly the one this names in 54% of cases at levels 10-13, over
    ALL half bars; the one twin_bars names (which exists for 58% of them) in 50%; this one's most-alike 58%: 65%
    (research/scratch/twin_pointer.py)."""
    n = len(edges) - 1; T = len(mel); fr = np.clip(np.round(np.asarray(edges) * 100).astype(int), 0, T - 1)
    half = np.array([np.asarray(mel[np.linspace(fr[u], max(fr[u + 1], fr[u] + 8) - 1, 8).astype(int).clip(0, T - 1)], np.float32).ravel() for u in range(n)])
    starts = [u for u in range(n - 1) if (b0 + u) % 2 == 0]; twin, alike = np.full(n, -1), np.zeros(n, np.float32)
    if len(starts) > 2:
        d = np.array([np.concatenate([half[u], half[u + 1]]) for u in starts]); d = d - d.mean(0); d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9; sim = d @ d.T
        for i in range(2, len(starts)):
            j = int(sim[i, :i - 1].argmax())
            for h in (0, 1):
                twin[starts[i] + h], alike[starts[i] + h] = starts[j] + h, sim[i, j]
    return twin, alike


def inputs(r, tok, V, a, b):
'''),
("""    assert pop([0, 1, (1 << 47) | 5]).tolist() == [0, 1, 3]
""", """    assert pop([0, 1, (1 << 47) | 5]).tolist() == [0, 1, 3]
    m_ = np.random.default_rng(0).normal(size=(1600, 80)).astype(np.float32); m_[1200:1600] = m_[400:800]      # bars 6-7 sound exactly like bars 2-3
    tw_, al_ = sound_twins(m_, np.arange(17) * 1.0, 4)
    assert tw_[12:16].tolist() == [4, 5, 6, 7] and al_[12] > 0.99 and tw_[:4].tolist() == [-1] * 4
""")])

sub("src/generate.py", [("""    if lift is not None:                                            # where the vocal carries the song, its sound starts count too (vocal_led)
""", """    told = bars.sound_twins(mel, grid.time_at(2.0 * (u0 + np.arange(nu + 1))), u0) if U == 2 and "pointer" in stock else None   # a network pointed at the half bar that sounds most alike
    if lift is not None:                                            # where the vocal carries the song, its sound starts count too (vocal_led)
"""),
("""        # The density dial: the model is asked for this level and for a few easier and harder ones (same draws), and the
""", """        if told is not None:
            chart["twin"], chart["alike"] = told
        if "aim" in stock:                                      # a network told what to aim for (train_aim.py: the level's typical busiest 8 s,
            chart["below"] = np.concatenate([chart["below"], np.full((nu, 1), float(stock["aim"][level - 1]) + np.log(density), np.float32)], 1)   # or steps a second): no dial
        # The density dial: the model is asked for this level and for a few easier and harder ones (same draws), and the
"""),
("""        if meta.get("bars_dial", "level") == "level":
""", """        if meta.get("bars_dial", "level") == "level" and "aim" not in stock:
""")])
