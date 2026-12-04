"""12-04 (NOTEBOOK "Which f15 change"): write Skye's videos as video_marks.py charts does, but tell the writer the end of
the audio is far away at every half bar (end_feats -> 1). Run with VIDEO_OUT / VIDEO_META set as for video_marks.py."""
import sys, runpy, numpy as np
sys.path[:0] = ["src", "research/scratch"]
import writer
writer.end_feats = lambda t: np.ones((len(t), 2), np.float32)
sys.argv = ["video_marks.py", "charts"]; runpy.run_path("research/scratch/video_marks.py", run_name="__main__")
