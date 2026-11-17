"""One-time edit of src/generate.py (11-17): the "only where a sound starts" filter can reach further than 20 ms.
Setting bars_reach (share of a 16th note either side of the line; 0.5 = half way to the next 16th line). Unset: the
code path of before, unchanged. Backup: runs/generate_before_reach.py"""
import pathlib, shutil
p = pathlib.Path("src/generate.py"); s = p.read_text(); shutil.copy(p, "runs/generate_before_reach.py")
a = """    heard = bars.near(z, fr) > 0.5                                  # something audibly starts at this position
"""
b = a + """    reach = meta.get("bars_reach")                                  # the filter below then counts a sound up to this share of a 16th note from the line (0.5: half way
    if reach:                                                       # to the next 16th line) instead of 20 ms: a stretch that sits off the tempo grid has its sounds between the lines
        w = max(int(round(reach * FPS * float(np.median(np.diff(grid.time_at(4.0 * (b0 + np.arange(nb + 1)))))) / 16)), 2)
        wide = lambda x: np.lib.stride_tricks.sliding_window_view(np.pad(np.asarray(x, np.float32), w, mode="edge"), 2 * w + 1).max(1)[fr]
        heard = wide(z) > 0.5
"""
c = """            ok &= heard | (bars.near(probs[level], fr) >= meta.get("bars_sure", 0.05)) | (False if led is None else led)"""
d = """            ok &= heard | ((wide(probs[level]) if reach else bars.near(probs[level], fr)) >= meta.get("bars_sure", 0.05)) | (False if led is None else led)"""
assert s.count(a) == 1 and s.count(c) == 1 and "bars_reach" not in s
p.write_text(s.replace(a, b).replace(c, d)); print("patched")
