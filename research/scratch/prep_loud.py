"""11-20 (NOTEBOOK "f13"; Skye: "taking stdev of volume or something and passing that in, rather than the absolute value"):
how loud every stored half bar is - the mean of its 40-band bytes, in the stored log units - by its number in the store
(data/bars48w/*_mel.npy, numbered val, train, valx, extra from 1) -> data/bars48w/loud.npy [numbers + 1] float32.
fill.py turns it into each half bar's loudness AGAINST ITS SONG (writer.loud_of: 0 = the song's typical moment, 1 = its
loud parts), which is what the network is told; src/writer.py works the same number out when it writes a chart.
  python research/scratch/prep_loud.py"""
import numpy as np, pathlib
D = pathlib.Path("data/bars48w"); out = [np.zeros(1, np.float32)]
for s in ("val", "train", "valx", "extra"):
    mel = np.load(D / f"{s}_mel.npy", mmap_mode="r")
    for a in range(0, len(mel), 20000): out.append(np.asarray(mel[a:a + 20000], np.float32).mean((1, 2)) * (12 / 255) - 6.0)
    print(s, len(mel), flush=True)
out = np.concatenate(out); np.save(D / "loud.npy", out); print(f"{len(out) - 1} half bars; loudness median {np.median(out[1:]):.2f}, 5th-95th percentile {np.percentile(out[1:], 5):.2f} to {np.percentile(out[1:], 95):.2f} (log units)")
