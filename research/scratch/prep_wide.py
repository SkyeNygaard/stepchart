"""The rhythm network's inputs rebuilt with another timing network (src/bars.py prep reads the one named in runs/meta.json;
here it is named on the command line and meta.json is not touched), then cut into half bars (src/halfbar.py prep).
Three inputs per position, no drums-down copies - what b5, b10c and b11s were trained on.
  python research/scratch/prep_wide.py <timing model> <48-grid folder> <half-bar folder>"""
import sys, subprocess
sys.path[:0] = ["src", "research/scratch"]
import place3, bars
name, out48, out24 = sys.argv[1:4]; orig = place3.load_model
place3.load_model = lambda _n, dev, *a: orig(name, dev, *a)
bars.DATA = out48; bars.prep("mps", splits=("val", "train"))
sys.exit(subprocess.run([sys.executable, "-W", "ignore", "src/halfbar.py", "prep", out48, out24]).returncode)
